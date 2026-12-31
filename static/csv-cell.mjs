// Shared by the research desk and the home-page audit, without loading review data.
export function csvCell(value) {
  let text = String(value ?? '').replace(/\r\n?|\n/g, '\r\n');
  // Quoting alone does not stop a spreadsheet from executing a pasted formula.
  if (/^[\s\u0000-\u001f]*[=+@\-＝＋－＠]|^[\t\r\n]/u.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}
