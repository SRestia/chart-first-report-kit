// Print paginator for print-ready PDFs: lays blocks onto fixed A4 pages by real measurement,
// so a chart never leaves half a page empty or gets separated from its title.
// Run after print media is emulated and fonts are loaded; screen view never runs this.
(() => {
  const wrap = document.querySelector('.wrap');
  const MIN_SCALE = 0.62;   // a chart may shrink to this width share to fill the rest of a page

  // side-by-side pairs: keep only title + chart + one-liner inside, move the notes below so they can flow
  document.querySelectorAll('.wrap .two').forEach(two => {
    let at = two;
    two.querySelectorAll('.box2 .foot').forEach(f => { at.after(f); at = f; });
  });

  // ---- 1. flatten the page into a list of blocks {el, card, kwn}
  const blocks = [];
  const push = (el, card, kwn = false) => blocks.push({el, card, kwn});
  [...wrap.children].forEach(node => {
    if (node.tagName !== 'SECTION') { push(node, null); return; }
    [...node.children].forEach(ch => {
      if (ch.tagName === 'UL' || ch.tagName === 'OL') {
        [...ch.children].forEach(li => { const u = ch.cloneNode(false); u.removeAttribute('id'); u.appendChild(li); push(u, node); });
      } else {
        push(ch, node, ch.tagName === 'H2' || ch.classList.contains('eyebrow'));
      }
    });
  });

  // ---- 2. page machinery
  const book = document.createElement('div'); book.id = 'book';
  document.body.insertBefore(book, wrap);
  let page, cardEl, cardSrc;
  const newPage = () => { page = document.createElement('div'); page.className = 'page'; book.appendChild(page); cardEl = null; cardSrc = undefined; };
  const over = () => page.scrollHeight > page.clientHeight + 1;
  const holder = card => {
    if (card === null) return page;
    if (cardSrc !== card) { cardEl = card.cloneNode(false); cardEl.removeAttribute('id'); page.appendChild(cardEl); cardSrc = card; }
    return cardEl;
  };
  const dropEmptyCard = () => { if (cardEl && !cardEl.children.length) { cardEl.remove(); cardEl = null; cardSrc = undefined; } };
  const tryPlace = b => { const h = holder(b.card); h.appendChild(b.el); if (!over()) return true; b.el.remove(); dropEmptyCard(); return false; };
  const pageEmpty = () => !page.children.length;

  // shrink every chart inside a block until it fits (down to MIN_SCALE)
  const svgsOf = el => [...el.querySelectorAll('svg.chart')].filter(s => !s.closest('.box2') || el.classList.contains('two'));
  const tryShrink = b => {
    const svgs = svgsOf(b.el); if (!svgs.length) return false;
    const lo = b.el.classList.contains('two') ? 0.5 : MIN_SCALE;   // the side-by-side pair has small charts, so it may shrink more
    for (let sc = 0.95; sc >= lo - 1e-9; sc -= 0.05) {
      svgs.forEach(s => { s.style.width = (sc * 100).toFixed(0) + '%'; s.style.marginInline = 'auto'; });
      if (tryPlace(b)) return true;
    }
    svgs.forEach(s => { s.style.width = ''; s.style.marginInline = ''; });
    return false;
  };

  // split a block holding a long table: rows that fit stay, the rest continues on the next page
  const trySplitTable = b => {
    const tbl = b.el.querySelector('table'); if (!tbl || tbl.rows.length < 8) return null;   // short tables move whole
    const rows = [...tbl.rows];
    const head = rows[0];
    for (let k = rows.length - 2; k >= 2; k--) {
      if (rows[k].classList.contains('grp')) continue;   // never end a page on a group heading row
      const a = b.el.cloneNode(true), ta = a.querySelector('table');
      [...ta.rows].slice(k + 1).forEach(r => r.remove());
      a.querySelectorAll('.one').forEach(x => x.remove());
      if (tryPlace({el: a, card: b.card})) {
        const rest = b.el.cloneNode(true), tr = rest.querySelector('table');
        [...tr.rows].slice(1, k + 1).forEach(r => r.remove());
        rest.querySelectorAll('h2').forEach(x => x.remove());
        const ct = rest.querySelector('.ctitle');
        if (ct) { const n = ct.querySelector('.ctn'); ct.innerHTML = `<span class="ctn">${n ? n.textContent : ''}（续）</span>`; }
        rest.querySelectorAll('.legend').forEach(x => x.remove());
        return {el: rest, card: b.card};
      }
    }
    return null;
  };

  // split a text block (paragraph / list item) at sentence ends so it can fill the rest of a page
  const isText = el => el.matches('p.read, p.foot, p.one, ul, ol');
  const trySplitText = b => {
    if (!isText(b.el)) return null;
    const host = b.el.matches('ul, ol') ? b.el.firstElementChild : b.el;
    if (!host) return null;
    const pieces = [];
    [...host.childNodes].forEach(n => {
      if (n.nodeType === 3) n.nodeValue.split(/(?<=[。；])/).forEach(t => t && pieces.push(document.createTextNode(t)));
      else pieces.push(n.cloneNode(true));
    });
    if (pieces.length < 2) return null;
    const mk = () => { const e = b.el.cloneNode(true); const h = e.matches('ul, ol') ? e.firstElementChild : e; h.innerHTML = ''; return [e, h]; };
    const [a, ha] = mk();
    holder(b.card).appendChild(a);
    let k = 0;
    while (k < pieces.length) { ha.appendChild(pieces[k]); if (over()) { pieces[k].remove(); break; } k++; }
    if (k === 0 || k === pieces.length) { a.remove(); dropEmptyCard(); return null; }
    const [r, hr] = mk(); pieces.slice(k).forEach(x => hr.appendChild(x));
    if (r.matches('ul, ol')) r.firstElementChild.style.listStyle = 'none';
    return {el: r, card: b.card};
  };

  // ---- 3. greedy packing
  newPage();
  for (let i = 0; i < blocks.length; i++) {
    let b = blocks[i];
    if (tryPlace(b)) {
      // keep headings / eyebrows with what follows
      if (b.kwn && i + 1 < blocks.length) {
        const nx = blocks[i + 1];
        const probe = nx.el.cloneNode(true);
        const h = holder(nx.card); h.appendChild(probe);
        const fits = !over() || svgsOf(nx.el).length || nx.el.querySelector('table');
        probe.remove();
        if (!fits && page.children.length > 1) { b.el.remove(); dropEmptyCard(); newPage(); tryPlace(b); }
      }
      continue;
    }
    if (tryShrink(b)) continue;
    const rest = trySplitTable(b) || trySplitText(b);
    if (rest) { blocks.splice(i + 1, 0, rest); continue; }
    if (!pageEmpty()) newPage();
    if (!tryPlace(b) && !tryShrink(b)) {
      const r2 = trySplitTable(b);
      if (r2) blocks.splice(i + 1, 0, r2);
      else holder(b.card).appendChild(b.el);   // taller than a page: let it overflow rather than vanish
    }
  }
  wrap.remove();
  return book.children.length;
})();
