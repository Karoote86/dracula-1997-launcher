// Applies a game-text language overlay (data\gamelang\<code>[_classic].dlo, made by tools\patches\lang_patch.py
// --overlay) to a rebuilt Dracula.exe. Same algorithm as lang_patch.py apply_overlay(): the translated texts go
// into a new section ".lang", every reference to an original string is rewritten after checking its old value.
using System;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;

namespace DraculaLauncher
{
    public static class LangPatcher
    {
        const int CaveSlot = 64;

        static uint U32(byte[] b, int at) { return BitConverter.ToUInt32(b, at); }
        static void Put(byte[] b, int at, uint v) { Array.Copy(BitConverter.GetBytes(v), 0, b, at, 4); }

        sealed class Pe
        {
            public int PeOff, NSec, Opt, SecTab;
            public uint SAlign, FAlign;
            public Pe(byte[] d)
            {
                PeOff = (int)U32(d, 0x3c); NSec = BitConverter.ToUInt16(d, PeOff + 6); Opt = PeOff + 24;
                SAlign = U32(d, Opt + 32); FAlign = U32(d, Opt + 36);
                SecTab = Opt + BitConverter.ToUInt16(d, PeOff + 20);
            }
            public string Name(byte[] d, int i) { return Encoding.ASCII.GetString(d, SecTab + i * 40, 8).TrimEnd('\0'); }
            public uint VSize(byte[] d, int i) { return U32(d, SecTab + i * 40 + 8); }
            public uint Va(byte[] d, int i) { return U32(d, SecTab + i * 40 + 12); }
            public uint RawSize(byte[] d, int i) { return U32(d, SecTab + i * 40 + 16); }
            public uint RawPtr(byte[] d, int i) { return U32(d, SecTab + i * 40 + 20); }
        }

        static uint Up(uint v, uint a) { return (v + a - 1) / a * a; }

        public static byte[] Apply(byte[] exe, byte[] blob)
        {
            if (blob.Length < 8 || Encoding.ASCII.GetString(blob, 0, 7) != "DRLANG1")
                throw new InvalidDataException(L.T("Not a language file"));
            byte[] b;
            using (var ms = new MemoryStream(blob, 8, blob.Length - 8))
            using (var ds = new DeflateStream(ms, CompressionMode.Decompress))
            using (var o = new MemoryStream()) { ds.CopyTo(o); b = o.ToArray(); }

            byte[] data = (byte[])exe.Clone();
            var pe = new Pe(data);
            for (int i = 0; i < pe.NSec; i++)
                if (pe.Name(data, i) == ".lang") throw new InvalidDataException(L.T("The EXE is already translated"));
            int last = pe.NSec - 1;
            uint va = 0x400000 + Up(pe.Va(data, last) + pe.VSize(data, last), pe.SAlign);
            int hires = -1;
            for (int i = 0; i < pe.NSec; i++) if (pe.Name(data, i) == ".hires") hires = i;

            int p = 0;
            int n = (int)U32(b, p); p += 4;
            var payload = new byte[n]; Array.Copy(b, p, payload, 0, n); p += n;
            int nf = (int)U32(b, p); p += 4;
            for (int i = 0; i < nf; i++) { int f = (int)U32(b, p); p += 4; Put(payload, f, U32(payload, f) + va); }
            int nops = (int)U32(b, p); p += 4;
            using (var sha = SHA256.Create())
                for (int i = 0; i < nops; i++)
                {
                    byte op = b[p++];
                    if (op == 1 || op == 2)
                    {
                        int at = (int)U32(b, p); uint old = U32(b, p + 4), v = U32(b, p + 8); p += 12;
                        Check(U32(data, at) == old, at);
                        Put(data, at, op == 1 ? va + v : v);
                    }
                    else if (op == 3)
                    {
                        int at = (int)U32(b, p); uint next = U32(b, p + 4), old = U32(b, p + 8), off = U32(b, p + 12); p += 16;
                        Check(U32(data, at) == old, at);
                        Put(data, at, unchecked(va + off - next));
                    }
                    else if (op == 4)
                    {
                        int at = (int)U32(b, p); int k = BitConverter.ToUInt16(b, p + 4); p += 6;
                        byte[] h = sha.ComputeHash(data, at, k);
                        for (int j = 0; j < 8; j++) Check(h[j] == b[p + j], at);
                        Array.Copy(b, p + 8, data, at, k); p += 8 + k;
                    }
                    else if (op == 5)
                    {
                        int k = BitConverter.ToUInt16(b, p); p += 2;
                        var slot = new byte[CaveSlot]; Array.Copy(b, p, slot, 0, k); p += k;
                        int m = BitConverter.ToUInt16(b, p); p += 2;
                        if (hires < 0) throw new InvalidDataException(L.T("Language file does not match the EXE"));
                        int lo = (int)pe.RawPtr(data, hires), hi = lo + (int)pe.RawSize(data, hires);
                        int at = Find(data, slot, lo, hi);
                        Check(at >= 0 && Find(data, slot, at + 1, hi) < 0, lo);
                        Array.Clear(data, at, CaveSlot);
                        Array.Copy(b, p, data, at, m); p += m;
                    }
                    else if (op == 6)
                    {
                        int off = (int)U32(b, p); uint tgt = U32(b, p + 4); p += 8;
                        Put(payload, off, unchecked(tgt - (va + (uint)off + 4)));
                    }
                    else throw new InvalidDataException(L.T("Language file damaged"));
                }
            return AddSection(data, pe, payload, va);
        }

        static void Check(bool ok, int at)
        {
            if (!ok) throw new InvalidDataException(L.T("Language file does not match the EXE (file offset 0x{0:x})", at));
        }

        static int Find(byte[] d, byte[] pat, int lo, int hi)
        {
            for (int i = lo; i + pat.Length <= hi; i++)
            {
                int j = 0;
                while (j < pat.Length && d[i + j] == pat[j]) j++;
                if (j == pat.Length) return i;
            }
            return -1;
        }

        // New section ".lang" (writable: the game rewrites the help texts in place at startup).
        static byte[] AddSection(byte[] data, Pe pe, byte[] payload, uint va)
        {
            uint raw = Up((uint)data.Length, pe.FAlign), rsize = Up((uint)payload.Length, pe.FAlign);
            int hdr = pe.SecTab + pe.NSec * 40;
            if (hdr + 40 > U32(data, pe.Opt + 60)) throw new InvalidDataException(L.T("No room for a new section"));
            var outp = new byte[raw + rsize];
            Array.Copy(data, outp, data.Length);
            Array.Copy(Encoding.ASCII.GetBytes(".lang\0\0\0"), 0, outp, hdr, 8);
            Put(outp, hdr + 8, (uint)payload.Length); Put(outp, hdr + 12, va - 0x400000);
            Put(outp, hdr + 16, rsize); Put(outp, hdr + 20, raw);
            for (int k = 24; k < 36; k++) outp[hdr + k] = 0;
            Put(outp, hdr + 36, 0xE0000020);
            Array.Copy(BitConverter.GetBytes((ushort)(pe.NSec + 1)), 0, outp, pe.PeOff + 6, 2);
            Put(outp, pe.Opt + 56, Up(va - 0x400000 + (uint)payload.Length, pe.SAlign));
            Array.Copy(payload, 0, outp, raw, payload.Length);
            return outp;
        }
    }
}
