// Dracula launcher: install from the user's own CD image / original install, settings, start the game.
using System;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyVersion("0.9.0.0")]
[assembly: System.Reflection.AssemblyFileVersion("0.9.0.0")]
[assembly: System.Reflection.AssemblyInformationalVersion("0.9 beta")]
[assembly: System.Reflection.AssemblyProduct("Vlad Tepes Dracula Launcher")]

namespace DraculaLauncher
{
    static class Program
    {
        public const string Version = "0.9 (beta)";   // fixes: 0.9.x, 1.0 later

        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            L.Init(AppDomain.CurrentDomain.BaseDirectory);
            Application.Run(new MainForm());
        }
    }

    sealed class MainForm : Form
    {
        readonly string home = AppDomain.CurrentDomain.BaseDirectory;
        readonly TextBox src = new TextBox(), dst = new TextBox(), log = new TextBox();
        readonly ComboBox level = new ComboBox(), disp = new ComboBox(), lang = new ComboBox(), glang = new ComboBox(), mouse = new ComboBox();
        readonly CheckBox blur = new CheckBox(), full = new CheckBox(), smooth = new CheckBox(), reg = new CheckBox();
        readonly TrackBar vol = new TrackBar();
        readonly Button bInstall = new Button(), bApply = new Button(), bPlay = new Button(), bGuide = new Button(), bOpen = new Button(), bRemove = new Button();
        readonly ProgressBar bar = new ProgressBar();
        readonly Label screenInfo = new Label();

        // look: black header with a gold-to-red title (the mood of the 1997 box), warm parchment body
        static readonly Color Blood = Color.FromArgb(128, 20, 14), Parchment = Color.FromArgb(246, 241, 230),
                              Ink = Color.FromArgb(48, 36, 28), Muted = Color.FromArgb(118, 104, 90);

        static Font Serif(float size, FontStyle st)
        {
            foreach (var n in new[] { "Book Antiqua", "Palatino Linotype", "Georgia" })
            {
                var f = new Font(n, size, st, GraphicsUnit.Pixel);
                if (f.Name == n) return f;
                f.Dispose();
            }
            return new Font(FontFamily.GenericSerif, size, st, GraphicsUnit.Pixel);
        }

        public MainForm()
        {
            Text = "Vlad Tepes Dracula - Launcher " + Program.Version;
            AutoScaleMode = AutoScaleMode.Dpi;
            ClientSize = new Size(660, 800);
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            Font = new Font("Segoe UI", 9f);
            BackColor = Parchment; ForeColor = Ink;

            // header banner: title, version, launcher language
            var head = new Panel { Bounds = new Rectangle(0, 0, ClientSize.Width, 84), BackColor = Color.Black };
            head.Paint += (s, e) =>
            {
                var gr = e.Graphics;
                gr.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
                using (var glow = new System.Drawing.Drawing2D.LinearGradientBrush(new Rectangle(0, 50, head.Width, 34),
                       Color.Black, Color.FromArgb(90, 14, 6), 90f))
                    gr.FillRectangle(glow, 0, 50, head.Width, 34);
                using (var path = new System.Drawing.Drawing2D.GraphicsPath())
                using (var ff = Serif(40f, FontStyle.Bold))
                {
                    path.AddString("DRACULA", ff.FontFamily, (int)FontStyle.Bold, 40f, new Point(16, 18), StringFormat.GenericDefault);
                    var r = path.GetBounds();
                    using (var fill = new System.Drawing.Drawing2D.LinearGradientBrush(r, Color.FromArgb(250, 214, 92),
                           Color.FromArgb(190, 28, 14), 90f))
                    using (var edge = new Pen(Color.FromArgb(60, 8, 4), 1.5f))
                    { gr.FillPath(fill, path); gr.DrawPath(edge, path); }
                }
                using (var f1 = Serif(14f, FontStyle.Bold))
                using (var b1 = new SolidBrush(Color.FromArgb(250, 214, 92)))
                    gr.DrawString("VLAD TEPES", f1, b1, 20, 4);
                using (var f2 = Serif(13f, FontStyle.Italic))
                using (var b2 = new SolidBrush(Color.FromArgb(225, 190, 170)))
                    gr.DrawString("Launcher " + Program.Version + "  ·  Windows 10/11", f2, b2, 250, 58);
            };
            Controls.Add(head);
            var ll = new Label { Text = L.T("Language:"), AutoSize = true, ForeColor = Color.FromArgb(225, 190, 170), BackColor = Color.Black };
            ll.Location = new Point(430, 14); head.Controls.Add(ll);
            lang.DropDownStyle = ComboBoxStyle.DropDownList; lang.SetBounds(500, 10, 144, 24);
            foreach (var l in L.Languages) lang.Items.Add(l[1]);
            lang.SelectedIndex = Array.FindIndex(L.Languages, l => l[0] == L.Code);
            lang.SelectedIndexChanged += (s, e) =>
            {
                string code = L.Languages[lang.SelectedIndex][0];
                if (code == L.Code) return;
                L.Choose(home, code);
                Application.Restart();
            };
            head.Controls.Add(lang);

            int y = 96;
            var g1 = Group(L.T("1. Installation (from your own CD)"), ref y, 150);
            Row(g1, 26, L.T("Source:"), src, L.T("CD image (.mds) or folder with an installed original game"), BrowseSource);
            Row(g1, 76, L.T("Target:"), dst, L.T("Folder for the modernized game"), BrowseTarget);
            reg.Text = L.T("Create registry entry and Start menu shortcut (asks for admin rights)");
            reg.Checked = true; reg.SetBounds(14, 122, 610, 22); Plain(reg); g1.Controls.Add(reg);

            // settings: one label column (x 14) and one control column (x 250), the same for every row
            var g2 = Group(L.T("2. Settings"), ref y, 300);
            const int cx = 250, cw = 210;
            int ry = 26;
            Label(g2, L.T("Start zoom level (battlefield):"), 14, ry + 4); Combo(g2, level, Settings.Levels, cx, ry, cw);
            ry += 32;
            Label(g2, L.T("Display resolution:"), 14, ry + 4); Combo(g2, disp, Settings.Displays, cx, ry, cw);
            screenInfo.AutoSize = true; screenInfo.ForeColor = Muted; screenInfo.Font = new Font("Segoe UI", 8.25f);
            screenInfo.Location = new Point(cx + cw + 10, ry + 5); g2.Controls.Add(screenInfo);
            disp.SelectedIndexChanged += (s, e) => ShowScreenInfo();
            ry += 32;
            Label(g2, L.T("Mouse controls:"), 14, ry + 4);
            Combo(g2, mouse, new[] { L.T("Modern (left select, right order)"), L.T("Original (1997)") }, cx, ry, cw + 150);
            ry += 32;
            Label(g2, L.T("Game language:"), 14, ry + 4);
            Combo(g2, glang, Array.ConvertAll(L.Languages, l => l[1]), cx, ry, cw);
            ry += 28;
            var gnote = new Label { Text = L.T("Fan translation, not complete: menus, unit names, voices and videos stay English."),
                                    ForeColor = Muted, AutoSize = false, Font = new Font("Segoe UI", 8.25f, FontStyle.Italic) };
            gnote.SetBounds(cx, ry, 380, 30); g2.Controls.Add(gnote);
            ry += 34;
            blur.Text = L.T("Blurred side bars in menus and on the strategy map (otherwise black)"); blur.SetBounds(14, ry, 610, 22);
            full.Text = L.T("Fullscreen (otherwise window)"); full.SetBounds(14, ry + 24, 610, 22);
            smooth.Text = L.T("Smooth picture (filter); off = sharp pixels"); smooth.SetBounds(14, ry + 48, 610, 22);
            foreach (var c in new Control[] { blur, full, smooth }) { Plain(c); g2.Controls.Add(c); }
            ry += 78;
            Label(g2, L.T("Music volume:"), 14, ry + 6);
            vol.SetBounds(cx - 6, ry, 380, 30); vol.Minimum = 0; vol.Maximum = 100; vol.TickFrequency = 10;
            vol.BackColor = Parchment; vol.AutoSize = false; vol.Height = 34; g2.Controls.Add(vol);

            Btn(bInstall, L.T("Install"), 14, y, false); bInstall.Click += (s, e) => Work(true);
            Btn(bApply, L.T("Apply settings"), 174, y, false); bApply.Click += (s, e) => Work(false);
            Btn(bGuide, L.T("Game guide"), 334, y, false); bGuide.Click += (s, e) => Guide();
            Btn(bPlay, L.T("Play"), 494, y, true); bPlay.Click += (s, e) => Play();
            y += 44;
            Btn(bOpen, L.T("Open game folder"), 14, y, false); bOpen.Height = 28; bOpen.Click += (s, e) => OpenFolder();
            Btn(bRemove, L.T("Uninstall..."), 494, y, false); bRemove.Height = 28; bRemove.Click += (s, e) => Remove();
            bar.SetBounds(174, y + 4, 310, 20); bar.Minimum = 0; bar.Maximum = 100;
            Controls.Add(bar);
            y += 38;
            log.Multiline = true; log.ReadOnly = true; log.ScrollBars = ScrollBars.Vertical;
            log.BackColor = Color.FromArgb(252, 250, 245); log.Font = new Font("Consolas", 8.25f);
            log.SetBounds(14, y, ClientSize.Width - 28, ClientSize.Height - y - 14); Controls.Add(log);

            dst.Text = @"C:\Games\Dracula";
            dst.TextChanged += (s, e) => LoadSettings();
            LoadSettings();
        }

        static void Plain(Control c) { c.Font = new Font("Segoe UI", 9f); c.ForeColor = Ink; }

        void Btn(Button b, string text, int x, int y, bool primary)
        {
            b.Text = text; b.SetBounds(x, y, 152, 36);
            b.FlatStyle = FlatStyle.Flat;
            b.FlatAppearance.BorderColor = primary ? Blood : Color.FromArgb(170, 150, 130);
            b.FlatAppearance.MouseOverBackColor = primary ? Color.FromArgb(160, 32, 22) : Color.FromArgb(226, 214, 192);
            b.BackColor = primary ? Blood : Color.FromArgb(236, 228, 212);
            b.ForeColor = primary ? Color.White : Ink;
            if (primary) b.Font = new Font("Segoe UI", 10f, FontStyle.Bold);
            Controls.Add(b);
        }

        GroupBox Group(string t, ref int y, int h)
        {
            var g = new GroupBox { Text = t, ForeColor = Blood, Font = new Font("Segoe UI", 9.75f, FontStyle.Bold) };
            g.SetBounds(14, y, ClientSize.Width - 28, h); Controls.Add(g); y += h + 12; return g;
        }

        void Row(GroupBox g, int y, string label, TextBox tb, string hint, EventHandler browse)
        {
            Label(g, label, 14, y + 4);
            tb.SetBounds(110, y, 400, 24); tb.Font = new Font("Segoe UI", 9f); g.Controls.Add(tb);
            var b = new Button { Text = L.T("Browse..."), FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(236, 228, 212),
                                 ForeColor = Ink, Font = new Font("Segoe UI", 9f) };
            b.FlatAppearance.BorderColor = Color.FromArgb(170, 150, 130);
            b.SetBounds(518, y - 1, 100, 26); b.Click += browse; g.Controls.Add(b);
            var h = new Label { Text = hint, ForeColor = Muted, AutoSize = true, Font = new Font("Segoe UI", 8.25f) };
            h.Location = new Point(110, y + 26); g.Controls.Add(h);
        }

        static void Label(Control p, string t, int x, int y)
        {
            p.Controls.Add(new Label { Text = t, AutoSize = true, Location = new Point(x, y), ForeColor = Ink, Font = new Font("Segoe UI", 9f) });
        }

        static void Combo(Control p, ComboBox c, string[] items, int x, int y, int w)
        {
            c.DropDownStyle = ComboBoxStyle.DropDownList; c.Items.AddRange(items); c.SetBounds(x, y, w, 24);
            c.Font = new Font("Segoe UI", 9f); c.ForeColor = SystemColors.WindowText; p.Controls.Add(c);
        }

        void BrowseSource(object s, EventArgs e)
        {
            using (var d = new OpenFileDialog { Filter = L.T("CD image (*.mds)|*.mds|Original game (Dracula.exe)|Dracula.exe"), Title = L.T("CD image or Dracula.exe of the original game") })
                if (d.ShowDialog(this) == DialogResult.OK)
                    src.Text = d.FileName.EndsWith(".mds", StringComparison.OrdinalIgnoreCase) ? d.FileName : Path.GetDirectoryName(d.FileName);
        }

        void BrowseTarget(object s, EventArgs e)
        {
            using (var d = new FolderBrowserDialog { Description = L.T("Target folder for the game") })
                if (d.ShowDialog(this) == DialogResult.OK) dst.Text = d.SelectedPath;
        }

        Settings Current()
        {
            return new Settings
            {
                Level = (string)level.SelectedItem, Display = (string)disp.SelectedItem, BlurBars = blur.Checked,
                Fullscreen = full.Checked, Smooth = smooth.Checked, MusicVolume = vol.Value,
                GameLang = L.Languages[Math.Max(0, glang.SelectedIndex)][0], ClassicMouse = mouse.SelectedIndex == 1
            };
        }

        void LoadSettings()
        {
            var st = Settings.Load(Path.Combine(dst.Text, Installer.SettingsName));
            level.SelectedItem = st.Level; disp.SelectedItem = st.Display; blur.Checked = st.BlurBars;
            full.Checked = st.Fullscreen; smooth.Checked = st.Smooth; vol.Value = st.MusicVolume;
            glang.SelectedIndex = Math.Max(0, Array.FindIndex(L.Languages, l => l[0] == st.GameLang));
            mouse.SelectedIndex = st.ClassicMouse ? 1 : 0;
            ShowScreenInfo();
        }

        void Say(string t) { BeginInvoke((Action)(() => log.AppendText(t + Environment.NewLine))); }
        void SetProgress(int p) { BeginInvoke((Action)(() => bar.Value = Math.Max(0, Math.Min(100, p)))); }

        void ShowScreenInfo()
        {
            string scr = Settings.ScreenSize();
            string sel = (string)disp.SelectedItem;
            screenInfo.Text = scr == null ? "" : L.T("Your screen: {0}", scr) + (scr == sel ? "" : L.T(" (scaled to fit)"));
        }

        void Work(bool install)
        {
            string source = src.Text.Trim(), target = dst.Text.Trim();
            if (install && source.Length == 0) { MessageBox.Show(this, L.T("Please choose the source first.")); return; }
            if (target.Length == 0) { MessageBox.Show(this, L.T("Please choose a target folder.")); return; }
            if (install && File.Exists(Path.Combine(target, "Dracula.exe")) &&
                MessageBox.Show(this, L.T("The target folder already contains the game. Overwrite the game files? (Save games are kept.)"),
                                Text, MessageBoxButtons.YesNo) != DialogResult.Yes) return;
            var st = Current();
            bool doReg = reg.Checked;
            SetBusy(true);
            new Thread(() =>
            {
                try
                {
                    var ins = new Installer(home) { Log = Say, Progress = SetProgress };
                    if (install)
                    {
                        ins.Install(source, target, st);
                        if (doReg)
                        {
                            Say(L.T("Registry entry and shortcut ..."));
                            Installer.WriteRegistry(target);
                            Installer.CreateShortcut(target, "Vlad Tepes Dracula");
                        }
                    }
                    else ins.Apply(target, st);
                    Say(install ? L.T("Installation complete. Have fun!") : L.T("Settings applied."));
                }
                catch (Exception ex) { Say(L.T("ERROR: {0}", ex.Message)); }
                finally { BeginInvoke((Action)(() => SetBusy(false))); }
            }) { IsBackground = true }.Start();
        }

        void SetBusy(bool b) { bInstall.Enabled = bApply.Enabled = bPlay.Enabled = bRemove.Enabled = !b; UseWaitCursor = b; if (b) bar.Value = 0; }

        void OpenFolder()
        {
            string t = dst.Text.Trim();
            if (!Directory.Exists(t)) { MessageBox.Show(this, L.T("The target folder does not exist yet.")); return; }
            System.Diagnostics.Process.Start("explorer.exe", "\"" + t + "\"");
        }

        void Remove()
        {
            string t = dst.Text.Trim();
            if (!Installer.IsInstall(t)) { MessageBox.Show(this, L.T("No game installed by this launcher was found in the target folder.")); return; }
            if (MessageBox.Show(this, L.T("Remove the game from\n{0}\n(including the Start menu shortcut and registry entry)?", t), Text,
                                MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes) return;
            SetBusy(true);
            new Thread(() =>
            {
                try
                {
                    new Installer(home) { Log = Say }.Uninstall(t);
                    Say(L.T("Removing the registry entry ..."));
                    Installer.DeleteRegistry();
                    Say(L.T("Game removed. Your save games stay in {0}", Installer.SavesHome));
                }
                catch (Exception ex) { Say(L.T("ERROR: {0}", ex.Message)); }
                finally { BeginInvoke((Action)(() => SetBusy(false))); }
            }) { IsBackground = true }.Start();
        }

        // Own guide (always available); the original manual is in the game folder after an image install.
        void Guide()
        {
            string html = L.GuidePath(home);
            System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(html) { UseShellExecute = true });
            string pdf = Path.Combine(dst.Text.Trim(), "MANUAL.PDF");
            if (File.Exists(pdf)) Say(L.T("Original manual: {0}", pdf));
        }

        void Play()
        {
            string exe = Path.Combine(dst.Text.Trim(), "Dracula.exe");
            if (!File.Exists(exe)) { MessageBox.Show(this, L.T("No game found in the target folder.")); return; }
            System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(exe) { WorkingDirectory = Path.GetDirectoryName(exe) });
        }
    }
}
