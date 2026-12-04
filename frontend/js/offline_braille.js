/* Client-side Grade 1 English <-> Braille Engine for Offline PWA Support */
window.OfflineBraille = (function () {
  const BASE = 0x2800;
  const DOT_BIT = { 1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08, 5: 0x10, 6: 0x20 };

  function dotsToBraille(dots) {
    let mask = 0;
    for (const d of dots) {
      if (DOT_BIT[d]) mask |= DOT_BIT[d];
    }
    return String.fromCharCode(BASE + mask);
  }

  function brailleToDots(ch) {
    const code = ch.charCodeAt(0) - BASE;
    if (code < 0 || code > 0x3f) return [];
    return Object.keys(DOT_BIT)
      .map(Number)
      .filter((d) => (code & DOT_BIT[d]) !== 0);
  }

  const CAP = dotsToBraille([6]);
  const WORD_CAP = CAP + CAP;
  const NUM = dotsToBraille([3, 4, 5, 6]);
  const LET = dotsToBraille([5, 6]);

  const L2B = {
    a: "⠁", b: "⠃", c: "⠉", d: "⠙", e: "⠑", f: "⠋", g: "⠛", h: "⠓", i: "⠊", j: "⠚",
    k: "⠅", l: "⠇", m: "⠍", n: "⠝", o: "⠕", p: "⠏", q: "⠟", r: "⠗", s: "⠎", t: "⠞",
    u: "⠥", v: "⠧", w: "⠺", x: "⠭", y: "⠽", z: "⠵"
  };
  const B2L = Object.fromEntries(Object.entries(L2B).map(([k, v]) => [v, k]));

  const D2B = { "1": "⠁", "2": "⠃", "3": "⠉", "4": "⠙", "5": "⠑", "6": "⠋", "7": "⠛", "8": "⠓", "9": "⠊", "0": "⠚" };
  const B2D = Object.fromEntries(Object.entries(D2B).map(([k, v]) => [v, k]));

  const P2B = { ",": "⠂", ";": "⠆", ":": "⠒", ".": "⠲", "!": "⠖", "?": "⠦", "'": "⠄", "-": "⠤", "–": "⠤", "—": "⠠⠤" };
  const B2P = { "⠂": ",", "⠆": ";", "⠒": ":", "⠲": ".", "⠖": "!", "⠦": "?", "⠄": "'", "⠤": "-" };

  const M2B = {
    "(": "⠐⠣", ")": "⠐⠜", "[": "⠨⠣", "]": "⠨⠜", '"': "⠘⠦", "“": "⠘⠦", "”": "⠘⠴",
    "/": "⠸⠌", "\\": "⠸⠡", "@": "⠈⠁", "#": "⠸⠹", "$": "⠈⠎", "%": "⠨⠴", "&": "⠈⠯",
    "*": "⠐⠔", "+": "⠐⠖", "=": "⠐⠶", "_": "⠨⠤", "<": "⠈⠣", ">": "⠈⠜", "~": "⠈⠔"
  };
  const B2M = {
    "⠐⠣": "(", "⠐⠜": ")", "⠨⠣": "[", "⠨⠜": "]", "⠘⠦": '"', "⠘⠴": '"',
    "⠸⠌": "/", "⠸⠡": "\\", "⠈⠁": "@", "⠸⠹": "#", "⠈⠎": "$", "⠨⠴": "%",
    "⠈⠯": "&", "⠐⠔": "*", "⠐⠖": "+", "⠐⠶": "=", "⠨⠤": "_", "⠈⠣": "<", "⠈⠜": ">", "⠈⠔": "~", "⠠⠤": "—"
  };

  function encode(text) {
    if (!text) return { braille: "", unsupported_chars: [], status: "empty" };
    let out = [];
    let unsupported = [];
    let inNum = false;
    let i = 0;

    while (i < text.length) {
      const ch = text[i];
      if (ch === "\n" || ch === "\r") {
        inNum = false;
        out.push("\n");
        if (ch === "\r" && text[i + 1] === "\n") i += 2;
        else i += 1;
        continue;
      }
      if (ch === " " || ch === "\t") {
        inNum = false;
        out.push(ch === " " ? " " : "  ");
        i += 1;
        continue;
      }
      if (ch >= "0" && ch <= "9") {
        if (!inNum) { out.push(NUM); inNum = true; }
        out.push(D2B[ch]);
        i += 1;
        continue;
      }
      if (inNum && (ch === "." || ch === ",") && i + 1 < text.length && text[i + 1] >= "0" && text[i + 1] <= "9") {
        out.push(P2B[ch]);
        i += 1;
        continue;
      }
      if (/^[A-Za-z]$/.test(ch)) {
        if (inNum) {
          if (ch >= "a" && ch <= "j") out.push(LET);
          inNum = false;
        }
        if (ch >= "A" && ch <= "Z") {
          let j = i;
          while (j < text.length && /^[A-Za-z]$/.test(text[j])) j++;
          const run = text.slice(i, j);
          if (run.length >= 2 && run === run.toUpperCase()) {
            out.push(WORD_CAP);
            for (const c of run) out.push(L2B[c.toLowerCase()]);
            i = j;
            continue;
          }
          out.push(CAP, L2B[ch.toLowerCase()]);
          i += 1;
          continue;
        }
        out.push(L2B[ch]);
        i += 1;
        continue;
      }
      inNum = false;
      if (ch === '"') {
        const opening = i === 0 || [" ", "\n", "\t", "(", "["].includes(text[i - 1]);
        out.push(M2B[opening ? "“" : "”"]);
        i += 1;
        continue;
      }
      if (P2B[ch]) { out.push(P2B[ch]); i += 1; continue; }
      if (M2B[ch]) { out.push(M2B[ch]); i += 1; continue; }
      unsupported.push({ char: ch, index: i, codepoint: "U+" + ch.charCodeAt(0).toString(16).toUpperCase().padStart(4, "0") });
      out.push(`[${ch}]`);
      i += 1;
    }
    return {
      braille: out.join(""),
      unsupported_chars: unsupported,
      status: unsupported.length ? "partial" : "success"
    };
  }

  function decode(braille) {
    if (!braille) return { text: "", unsupported_cells: [], status: "empty" };
    let out = [];
    let unsupported = [];
    let i = 0;
    let capNext = false;
    let capWord = false;
    let numMode = false;

    while (i < braille.length) {
      const ch = braille[i];
      if (ch === "\n" || ch === "\r") {
        capNext = capWord = numMode = false;
        out.push("\n");
        if (ch === "\r" && braille[i + 1] === "\n") i += 2;
        else i += 1;
        continue;
      }
      if (ch === " " || ch === "\t" || ch === "\u2800") {
        capNext = capWord = numMode = false;
        out.push(" ");
        i += 1;
        continue;
      }
      if (ch === CAP) {
        numMode = false;
        if (braille[i + 1] === CAP) { capWord = true; capNext = false; i += 2; continue; }
        if (B2M[braille.slice(i, i + 2)]) {
          out.push(B2M[braille.slice(i, i + 2)]);
          capWord = capNext = false;
          i += 2;
          continue;
        }
        capNext = true;
        i += 1;
        continue;
      }
      if (ch === NUM) { numMode = true; capNext = capWord = false; i += 1; continue; }
      if (ch === LET) { numMode = false; capWord = false; i += 1; continue; }
      if (numMode) {
        if (B2D[ch]) { out.push(B2D[ch]); i += 1; continue; }
        if ((ch === "⠲" || ch === "⠂") && i + 1 < braille.length && B2D[braille[i + 1]]) {
          out.push(B2P[ch]);
          i += 1;
          continue;
        }
        numMode = false;
      }
      if (i + 1 < braille.length && B2M[braille.slice(i, i + 2)]) {
        capNext = capWord = false;
        out.push(B2M[braille.slice(i, i + 2)]);
        i += 2;
        continue;
      }
      if (B2L[ch]) {
        let ltr = B2L[ch];
        if (capWord || capNext) { ltr = ltr.toUpperCase(); capNext = false; }
        out.push(ltr);
        i += 1;
        continue;
      }
      if (B2P[ch]) {
        capNext = capWord = false;
        out.push(B2P[ch]);
        i += 1;
        continue;
      }
      capNext = capWord = false;
      const code = ch.charCodeAt(0);
      if (code >= 0x2800 && code <= 0x28ff) {
        unsupported.push({ cell: ch, index: i });
        out.push(`[${ch}]`);
      } else {
        unsupported.push({ cell: ch, index: i });
        out.push(ch);
      }
      i += 1;
    }
    return { text: out.join(""), unsupported_cells: unsupported, status: unsupported.length ? "partial" : "success" };
  }

  return { encode, decode, dotsToBraille, brailleToDots };
})();
