// Keep the original Markdown table readable when JavaScript is unavailable.
document.querySelectorAll(".results-table table").forEach(table => {
  if (table.querySelector(".benchmark-sort")) return;
  const body = table.tBodies[0];
  const total = body.lastElementChild;
  if (total?.cells[0].textContent.trim() === "Total") {
    table.createTFoot().append(total);
  }

  const names = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
  const rows = Array.from(body.rows);
  const headers = Array.from(table.tHead.rows[0].cells);

  function sortKey(cell) {
    const text = cell.textContent.trim();
    if (!text || text === "—") return null;
    if (cell.cellIndex === 0 || headers[cell.cellIndex].textContent.trim() === "Format") return text;
    const time = text.match(/^(\d+)h(\d{2})/);
    if (time) return [Number(time[1]) * 60 + Number(time[2])];
    // Numeric prefixes cover grouped MiB, decimal hours, ratios and percentages.
    return text.replaceAll(",", "").split(/[–/]/).map(Number.parseFloat);
  }

  // Compare ranges and lists of distinct sampling rates one value at a time.
  function compareNumbers(a, b) {
    for (let i = 0; i < Math.min(a.length, b.length); i++) {
      if (a[i] !== b[i]) return a[i] - b[i];
    }
    return a.length - b.length;
  }

  headers.forEach((header, index) => {
    const values = rows.map(row => ({ row, key: sortKey(row.cells[index]) }));
    const button = document.createElement("button");
    button.type = "button";
    button.className = "benchmark-sort";
    button.textContent = header.textContent;
    header.scope = "col";
    header.replaceChildren(button);

    button.addEventListener("click", () => {
      const descending = header.getAttribute("aria-sort") === "ascending";
      headers.forEach(item => item.removeAttribute("aria-sort"));
      header.setAttribute("aria-sort", descending ? "descending" : "ascending");
      // Start from the published order for ties. Missing measurements always go last.
      const sorted = values.slice().sort(({ key: a }, { key: b }) => {
        if (a === null || b === null) return Number(a === null) - Number(b === null);
        const order = typeof a === "string" ? names.compare(a, b) : compareNumbers(a, b);
        return descending ? -order : order;
      });
      body.append(...sorted.map(item => item.row));
    });
  });
});
