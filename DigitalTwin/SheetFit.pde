/**
 * @brief Fits the twin's sheet to a real robot scan (the A key).
 * @details The twin assumes the paper was printed at the size it was told and
 * that the robot started on the printed cross. Neither is guaranteed: a
 * printer's "fit to page" shrinks the drawing, and a robot placed by eye
 * starts somewhere else. This finds the size and position of the sheet that
 * best match what the robot's sensors actually saw: it tries scales and
 * shifts, predicts the darkness the robot should have seen at every cell it
 * covered, and keeps the one with the highest correlation. Coarse search
 * first (whole range), then a fine one around the best.
 */
class SheetFit_c {
  float scale = 1, dx = 0, dy = 0;   // the fitted sheet: size x scale, moved by (dx, dy) mm
  float before = 0, after = 0;       // correlation with the robot scan, before and after
  int cells = 0;                     // robot cells used

  // Robot scan cells: world position and darkness 0..1.
  float[] cx, cy, cd;
  // The sheet as darkness, blurred like the sensor footprint.
  float[] dark;
  int sw, sh;
  float offX, offY, offDark;

  /**
   * @return false if the scan has too little data to fit.
   * @param real The robot's rebuild (loaded with L).
   * @param surface The twin's sheet (1 px per mm), centred on (offXIn, offYIn).
   */
  boolean run(RasterImage_c real, PImage surface, float offXIn, float offYIn, float offImage) {
    offX = offXIn;
    offY = offYIn;
    offDark = 1 - offImage;
    sw = surface.width;
    sh = surface.height;
    surface.loadPixels();
    dark = new float[sw * sh];
    for (int i = 0; i < dark.length; i++) {
      int c = surface.pixels[i];
      float r = (0.299 * ((c >> 16) & 0xFF) + 0.587 * ((c >> 8) & 0xFF) + 0.114 * (c & 0xFF)) / 255.0;
      dark[i] = 1 - r;
    }
    dark = boxBlur(boxBlur(dark, sw, sh, 2), sw, sh, 2);   // ~ the sensor's few-mm spot

    FloatList xs = new FloatList(), ys = new FloatList(), ds = new FloatList();
    for (int j = 0; j < real.h; j++) {
      for (int i = 0; i < real.w; i++) {
        float wx = real.x0 + i + 0.5, wy = real.y0 + j + 0.5;
        if (wx < real.tx0 || wx > real.tx1 || wy < real.ty0 || wy > real.ty1) continue;
        float d = real.darknessAt(i, j);
        if (d < 0) continue;
        xs.append(wx); ys.append(wy); ds.append(d);
      }
    }
    cells = ds.size();
    if (cells < 200) return false;
    cx = xs.toArray(); cy = ys.toArray(); cd = ds.toArray();

    before = score(1, 0, 0, 1);
    // Coarse: every 3rd cell, scale 0.6..1.4, shifts up to 60 mm.
    float best = -2;
    for (float s = 0.6; s <= 1.401; s += 0.02) {
      for (float x = -60; x <= 60; x += 3) {
        for (float y = -60; y <= 60; y += 3) {
          float v = score(s, x, y, 3);
          if (v > best) { best = v; scale = s; dx = x; dy = y; }
        }
      }
    }
    // Fine: every cell, around the coarse answer.
    float s0 = scale, x0 = dx, y0 = dy;
    for (float s = s0 - 0.03; s <= s0 + 0.0301; s += 0.005) {
      for (float x = x0 - 3; x <= x0 + 3.01; x += 0.5) {
        for (float y = y0 - 3; y <= y0 + 3.01; y += 0.5) {
          float v = score(s, x, y, 1);
          if (v > best) { best = v; scale = s; dx = x; dy = y; }
        }
      }
    }
    after = best;
    return true;
  }

  /** @return Pearson correlation between the robot's darkness and the sheet moved/scaled by (s, x, y). */
  float score(float s, float x, float y, int step) {
    double sa = 0, sb = 0, saa = 0, sbb = 0, sab = 0;
    int n = 0;
    float hw = sw / 2.0, hh = sh / 2.0, inv = 1 / s;
    for (int k = 0; k < cells; k += step) {
      int px = floor(hw + (cx[k] - offX - x) * inv);
      int py = floor(hh - (cy[k] - offY - y) * inv);
      float p = (px < 0 || py < 0 || px >= sw || py >= sh) ? offDark : dark[py * sw + px];
      float a = cd[k];
      sa += a; sb += p; saa += a * a; sbb += p * p; sab += a * p;
      n++;
    }
    double va = saa - sa * sa / n, vb = sbb - sb * sb / n;
    if (va <= 1e-9 || vb <= 1e-9) return -1;
    return (float) ((sab - sa * sb / n) / Math.sqrt(va * vb));
  }

  /** @return The sheet image at the fitted size (still 1 px per mm). */
  PImage scaledSheet(PImage surface) {
    int w = max(1, round(surface.width * scale)), h = max(1, round(surface.height * scale));
    PImage out = createImage(w, h, RGB);
    out.copy(surface, 0, 0, surface.width, surface.height, 0, 0, w, h);
    return out;
  }

  float[] boxBlur(float[] src, int w, int h, int r) {
    float[] tmp = new float[src.length], out = new float[src.length];
    for (int y = 0; y < h; y++) {
      for (int x = 0; x < w; x++) {
        float s = 0; int n = 0;
        for (int k = max(0, x - r); k <= min(w - 1, x + r); k++) { s += src[y * w + k]; n++; }
        tmp[y * w + x] = s / n;
      }
    }
    for (int y = 0; y < h; y++) {
      for (int x = 0; x < w; x++) {
        float s = 0; int n = 0;
        for (int k = max(0, y - r); k <= min(h - 1, y + r); k++) { s += tmp[k * w + x]; n++; }
        out[y * w + x] = s / n;
      }
    }
    return out;
  }
}
