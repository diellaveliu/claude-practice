#!/usr/bin/env node
// Usage: node check-contrast.js <foreground-hex> <background-hex>
// Prints the WCAG contrast ratio and PASS/FAIL against AA (4.5:1). Exit 1 on FAIL.

function parse(hex) {
  let h = String(hex || '').replace('#', '');
  if (h.length === 3) h = h.split('').map((c) => c + c).join('');
  if (!/^[0-9a-fA-F]{6}$/.test(h)) {
    console.error(`Invalid hex color: ${hex}`);
    process.exit(2);
  }
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
}

function luminance([r, g, b]) {
  const [R, G, B] = [r, g, b].map((v) => {
    v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * R + 0.7152 * G + 0.0722 * B;
}

const [fg, bg] = process.argv.slice(2);
if (!fg || !bg) {
  console.error('Usage: node check-contrast.js <foreground-hex> <background-hex>');
  process.exit(2);
}

const l1 = luminance(parse(fg));
const l2 = luminance(parse(bg));
const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
const pass = ratio >= 4.5;
console.log(`${fg} on ${bg}: ${ratio.toFixed(2)}:1 ${pass ? 'PASS' : 'FAIL'} (AA text needs 4.5:1)`);
process.exit(pass ? 0 : 1);
