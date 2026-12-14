const officeRelationships = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const relationships = 'http://schemas.openxmlformats.org/package/2006/relationships';
const sheetNamespace = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main';
const contentTypes = 'http://schemas.openxmlformats.org/package/2006/content-types';
const workbookType = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
const xmlHeader = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
const xmlText = value => value.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]/g, '')
  .replace(/[&<>]/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[char]);

function cellRows(items) {
  const chunks = items.filter(({ str, transform }) => str?.trim() &&
    Math.abs(transform[1]) < 0.1 && Math.abs(transform[2]) < 0.1)
    .map(({ str, transform, width, height }) => ({
      text: str.trim(), x: transform[4], y: transform[5], end: transform[4] + width, height,
    }));
  chunks.sort((a, b) => b.y - a.y || a.x - b.x);
  const lines = [];
  for (const chunk of chunks) {
    const previous = lines.at(-1);
    if (previous && Math.abs(previous.y - chunk.y) <= 2) previous.chunks.push(chunk);
    else lines.push({ y: chunk.y, chunks: [chunk] });
  }
  return lines.map(line => {
    const cells = [];
    line.chunks.sort((a, b) => a.x - b.x);
    for (const chunk of line.chunks) {
      const cell = cells.at(-1);
      if (cell && chunk.x - cell.end < Math.max(8, chunk.height * 0.7)) {
        cell.text += (chunk.x - cell.end > 1 ? ' ' : '') + chunk.text;
        cell.end = Math.max(cell.end, chunk.end);
      } else {
        cells.push({ ...chunk });
      }
    }
    return cells;
  }).filter(row => row.length > 1);
}

function alignedTable(items) {
  const rows = cellRows(items);
  const columns = [];
  const matches = [];
  for (const row of rows) {
    const cells = new Map();
    for (const cell of row) {
      let column = columns.find(candidate => Math.abs(candidate.x - cell.x) <= 6);
      if (!column) {
        if (columns.length >= 100) throw 'The PDF exceeds the spreadsheet size limit.';
        columns.push(column = { x: cell.x, uses: 0 });
      }
      column.uses++;
      cells.set(column, cell.text);
    }
    matches.push(cells);
  }
  const stable = columns.filter(column => column.uses >= 2).sort((a, b) => a.x - b.x);
  if (stable.length < 2) return [];
  return matches.map(row => stable.map(column => row.get(column) ?? ''))
    .filter(row => row.filter(Boolean).length >= 2);
}

function columnName(index) {
  let name = '';
  for (let number = index + 1; number > 0; number = Math.floor((number - 1) / 26)) {
    name = String.fromCharCode(65 + ((number - 1) % 26)) + name;
  }
  return name;
}

export async function pdfSpreadsheet(pdf) {
  const sheets = [];
  let cellCount = 0;
  for (let page = 1; page <= pdf.numPages; page++) {
    const { items } = await (await pdf.getPage(page)).getTextContent();
    if (items.length > 20_000) throw 'The PDF exceeds the spreadsheet size limit.';
    const rows = alignedTable(items);
    if (rows.length < 2) continue;
    cellCount += rows.length * rows[0].length;
    if (sheets.length >= 15 || cellCount > 10_000 || rows.some(row => row.some(cell => cell.length > 4000))) {
      throw 'The PDF exceeds the spreadsheet size limit.';
    }
    sheets.push({ name: `Page ${page}`, rows });
  }
  if (!sheets.length) throw 'No aligned text table was found.';

  const files = [];
  const part = (name, body) => files.push(new File([xmlHeader, body], name));
  const sheetList = [];
  const links = [];
  const overrides = [];
  sheets.forEach(({ name, rows }, offset) => {
    const id = offset + 1;
    const path = `worksheets/sheet${id}.xml`;
    sheetList.push(`<sheet name="${name}" sheetId="${id}" r:id="rId${id}"/>`);
    links.push(`<Relationship Id="rId${id}" Type="${officeRelationships}/worksheet" Target="${path}"/>`);
    overrides.push(`<Override PartName="/xl/${path}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`);
    const cells = rows.map((row, y) => {
      const body = row.map((value, x) => value ?
        `<c r="${columnName(x)}${y + 1}" t="inlineStr"><is><t xml:space="preserve">${xmlText(value)}</t></is></c>` : '').join('');
      return `<row r="${y + 1}">${body}</row>`;
    }).join('');
    part(`xl/${path}`, `<worksheet xmlns="${sheetNamespace}"><sheetData>${cells}</sheetData></worksheet>`);
  });
  part('[Content_Types].xml', `<Types xmlns="${contentTypes}">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="xml" ContentType="application/xml"/>
    <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
    ${overrides.join('')}</Types>`);
  part('_rels/.rels', `<Relationships xmlns="${relationships}">
    <Relationship Id="rId1" Type="${officeRelationships}/officeDocument" Target="xl/workbook.xml"/>
    </Relationships>`);
  part('xl/workbook.xml', `<workbook xmlns="${sheetNamespace}" xmlns:r="${officeRelationships}">
    <sheets>${sheetList.join('')}</sheets></workbook>`);
  part('xl/_rels/workbook.xml.rels', `<Relationships xmlns="${relationships}">${links.join('')}</Relationships>`);
  const zip = await NovaFiles.zipParts(files);
  return new Blob([zip], { type: workbookType });
}
