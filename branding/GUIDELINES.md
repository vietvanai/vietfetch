# VietFetch — Digital identity v1.0

## Logo
Approved concept A: a bold V made from a ribbon with a flowing open cut. The shoulders use clean angles; the lower return is curved. This is a manually reconstructed vector interpretation of the selected raster concept, not a pixel-identical tracing. Use `masters/symbol-light.svg` as the symbol master; horizontal and stacked versions use the same geometry. Wordmark artwork is outlined (Inter Display ExtraBold, OFL-1.1); no font file is distributed. Use the OS system font for UI copy.

| Role | Hex | RGB |
|---|---|---|
| Ribbon teal | #0DADA2 | 13,173,162 |
| Deep teal | #07585C | 7,88,92 |
| Dark-mode mint | #42D8CA | 66,216,202 |
| Dark-mode pale mint | #D3F5F1 | 211,245,241 |
| Monochrome | #111111 / #FFFFFF | 17,17,17 / 255,255,255 |

For text/UI controls use the existing accessible UI semantic tokens, not the logo accent indiscriminately. Light brand artwork on pale neutral surfaces; dark version on dark neutral surfaces. White symbol on deep teal for the app icon. Black/white versions work without color differentiation. No gradients, outlines, skew, stretch, shadows or changes to the negative-space cut. Keep external clear space at least 1/8 of the symbol's 256-unit canvas (32 units). Use horizontal lockup at >= 150px wide; stacked at >= 160px wide; symbol alone >= 32px. Use `icons/app-icon-small.svg` for <=32px raster application icons. Use ICO for Windows, ICNS for macOS. These are assets, not signed installers.

Brand voice: direct, precise, trustworthy. Product name VietFetch; descriptor Download Manager. Optional slogan: Download smarter. Move faster. Do not add slogan to tiny icons.

## Handoff
- `masters/`: outlined SVG, transparent PNG for light/dark/black/white; horizontal, stacked, wordmark-only and symbol-only SVG.
- `icons/`: app-icon master, small-size master, PNG sizes, ICO/ICNS, favicon and web icons.
- `qa/`: actual-size identity board, structural SVG audit, visual test HTML. Audit warnings for the stock outlined letter V's original diagonal angles are intentional font geometry; no raster/text/filter in masters.
- No independent trademark clearance, print proof or native Windows/macOS icon acceptance has been performed. Confirm before public release.
