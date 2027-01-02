import {copy} from './plate.mjs';

const share = document.querySelector('[data-copy-record]');
if (share) {
  share.hidden = false;
  share.addEventListener('click', () => {
    const address = new URL(location.href);
    address.search = '';
    address.hash = '';
    copy(address.href, '주소를 복사했습니다.');
  });
}

const lookup = document.querySelector('#lookup');
if (lookup) {
  const search = lookup.closest('[role=search]');
  const clear = search.querySelector('button');
  const status = search.querySelector('[role=status]');
  const normalize = s => s.normalize('NFKC').toLowerCase().replace(/[\s\p{Pd}]/gu, '');
  const blocks = [...document.querySelectorAll('.record-sections > section')].map(section => ({
    section, rows: [...section.querySelectorAll('[data-record]')].map(row =>
      [row, normalize(row.textContent + ' ' + row.dataset.record)]),
  }));
  const filter = () => {
    const query = normalize(lookup.value);
    clear.hidden = !lookup.value;
    document.querySelector('.record-browse').hidden = Boolean(query);
    const [q,d] = blocks.map(({section, rows}) => {
      let matched = 0;
      for (const [row, text] of rows) {
        row.hidden = !text.includes(query);
        if (!row.hidden) matched++;
      }
      section.hidden = Boolean(query) && !matched;
      const jump = document.querySelector('.record-links a[href="#' + section.id + '"]');
      if (jump) jump.hidden = section.hidden;
      return matched;
    });
    status.textContent = !query ? '' : q + d ? '질문 ' + q + '개 · 허가 ' + d + '건'
      : '일치하는 자료가 없습니다. 제품 이름의 일부나 허가번호를 입력하세요.';
  };
  lookup.addEventListener('input', filter);
  clear.addEventListener('click', () => {lookup.value = ''; filter(); lookup.focus();});
  window.addEventListener('pageshow', filter);
  filter();
  search.hidden = false;
}
