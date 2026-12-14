# Makes the island (notch) movable: drag it anywhere, position is saved, tray item resets it.
import io, sys, os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')

def edit(rel, pairs):
    p = os.path.join(ROOT, rel)
    with io.open(p, 'r', encoding='utf-8-sig', newline='') as f:
        s = f.read()
    nl = '\r\n' if '\r\n' in s else '\n'
    for old, new in pairs:
        old = old.replace('\n', nl); new = new.replace('\n', nl)
        if new in s:
            continue  # already applied
        if s.count(old) != 1:
            sys.exit('PATCH FAILED in %s: anchor found %d times: %s' % (rel, s.count(old), old[:70]))
        s = s.replace(old, new, 1)
    with io.open(p, 'w', encoding='utf-8-sig', newline='') as f:
        f.write(s)
    print('patched', rel)

# ---- Settings
edit('Core/Settings.cs', [(
'''        // Location & calculation''',
'''        /// <summary>Where the island sits: IslandX = its centre as a fraction of the screen width (0.5 = middle), IslandY = distance from the top edge in DIPs (0 = attached to the top).</summary>
        double? liveX, liveY;   // position while dragging (not written to disk until the drag ends)
        public double IslandX { get { return liveX ?? k.Dbl("islandX", 0.5); } set { liveX = null; Set("islandX", value); } }
        public double IslandY { get { return liveY ?? k.Dbl("islandY", 0); } set { liveY = null; Set("islandY", value); } }
        public void MoveIsland(double x, double y, bool save)
        {
            if (!save) { liveX = x; liveY = y; return; }
            liveX = liveY = null; k.Set("islandX", x); Set("islandY", y);
        }
        // Location & calculation''')])

# ---- Tray
edit('UI/Tray.cs', [
('public Action Settings, Journal,', 'public Action ResetIsland, Settings, Journal,'),
('''            Add(L.tr("جرّب شاشة الصلاة")''',
'''            Add(L.tr("رجّع النوتش للمنتصف"), () => { if (ResetIsland != null) ResetIsland(); });
            Add(L.tr("جرّب شاشة الصلاة")''')])

# ---- App
edit('App.cs', [('tray = new TrayIcon(engine) { Settings', 'tray = new TrayIcon(engine) { ResetIsland = () => island.ResetPosition(), Settings')])

# ---- Island
REPOS_OLD = '''            int pw = (int)Math.Ceiling(winW * scale), ph = (int)Math.Ceiling(winH * scale);
            Left = b.X / scale + (b.Width / scale - winW) / 2; Top = b.Y / scale;
            Native.Place(this, b.X + (b.Width - pw) / 2, b.Y, pw, ph, true, true);
        }
'''
REPOS_NEW = '''            double scrW = b.Width / scale, scrH = b.Height / scale;
            // centre = IslandX of the screen width; kept fully on screen as the island grows
            double left = Math.Max(0, Math.Min(scrW - winW, scrW * Clamp01(AppSettings.I.IslandX) - winW / 2));
            double top = Math.Max(0, Math.Min(Math.Max(0, scrH - winH), AppSettings.I.IslandY));
            Left = b.X / scale + left; Top = b.Y / scale + top;
            int pw = (int)Math.Ceiling(winW * scale), ph = (int)Math.Ceiling(winH * scale);
            Native.Place(this, b.X + (int)Math.Round(left * scale), b.Y + (int)Math.Round(top * scale), pw, ph, true, true);
        }
        static double Clamp01(double v) { return Math.Max(0, Math.Min(1, v)); }

        // ---------- moving the island ----------
        // Drag the idle pill (or Ctrl+drag when it is open) anywhere on the screen. Near the top edge it snaps back to the top.
        bool dragArmed, dragging, justDragged; System.Drawing.Point dragStart; double dragFx, dragY;
        void InitDrag()
        {
            PreviewMouseLeftButtonDown += (s, e) =>
            {
                if (suppressed || !(mode == Mode.Idle || (Keyboard.Modifiers & ModifierKeys.Control) != 0)) return;
                dragArmed = true; dragging = false; dragStart = System.Windows.Forms.Cursor.Position; dragFx = AppSettings.I.IslandX; dragY = AppSettings.I.IslandY;
            };
            PreviewMouseMove += (s, e) =>
            {
                if (!dragArmed) return;
                if (e.LeftButton != MouseButtonState.Pressed) { dragArmed = dragging = false; return; }
                var c = System.Windows.Forms.Cursor.Position; var b = ScreenBounds; double scale = Native.ScaleFor(b);
                int dx = c.X - dragStart.X, dy = c.Y - dragStart.Y;
                if (!dragging)
                {
                    if (Math.Abs(dx) < 5 && Math.Abs(dy) < 5) return;
                    dragging = true; if (hoverTimer != null) hoverTimer.Stop(); CaptureMouse();
                }
                double y = dragY + dy / scale;
                SetPosition(dragFx + dx / (double)b.Width, y < 14 ? 0 : y, false);
                e.Handled = true;
            };
            PreviewMouseLeftButtonUp += (s, e) =>
            {
                bool was = dragging; dragArmed = dragging = false;
                if (!was) return;
                ReleaseMouseCapture(); justDragged = true; e.Handled = true;
                var b = ScreenBounds; double scale = Native.ScaleFor(b);
                // store the position as it is actually shown (clamped on screen)
                double fx = (Left - b.X / scale + winW / 2) / (b.Width / scale), y = Top - b.Y / scale;
                SetPosition(fx, y < 14 ? 0 : y, true);
            };
        }
        void SetPosition(double fx, double y, bool save)
        {
            AppSettings.I.MoveIsland(Clamp01(fx), Math.Max(0, y), save);
            Reposition();
        }
        /// <summary>Put the island back in the middle of the top edge.</summary>
        public void ResetPosition() { AppSettings.I.IslandX = 0.5; AppSettings.I.IslandY = 0; Reposition(); }
'''
edit('UI/Island.cs', [
('            BuildIdle();\n            MouseEnter', '            BuildIdle(); InitDrag();\n            MouseEnter'),
('MouseLeftButtonUp += (s, ev) => { if (mode == Mode.Idle && !suppressed) GoOpen(); };',
 'MouseLeftButtonUp += (s, ev) => { if (justDragged) { justDragged = false; return; } if (mode == Mode.Idle && !suppressed) GoOpen(); };'),
('Left = b0.X / sc0 + (b0.Width / sc0 - winW) / 2; Top = b0.Y / sc0;',
 'Left = b0.X / sc0 + Math.Max(0, Math.Min(b0.Width / sc0 - winW, b0.Width / sc0 * Clamp01(AppSettings.I.IslandX) - winW / 2)); Top = b0.Y / sc0 + Math.Max(0, AppSettings.I.IslandY);'),
(REPOS_OLD, REPOS_NEW)])
