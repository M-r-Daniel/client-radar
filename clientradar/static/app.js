'use strict';
const get = id => document.getElementById(id);
const post = async (path, data) => {
  const response = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
  const value = await response.json();
  if (!response.ok) throw Error(window.CRLang.ownedMessage('error',value.error) ?? window.CRLang.t('تعذّر الفحص',"Review failed"));
  return value;
};
let planOptions = null;
let nextPlanCursor = null;
const loadPlans = async (cursor, reset) => {
  const dest = get('plan-output');
  const more = get('more-plans');
  more.disabled = true;
  get('planning').querySelector('button').disabled = true;
  if (reset) dest.replaceChildren();
  try {
    const page = await post('/api/plan-page', {...planOptions, cursor});
    for (const value of page.queries) {
      const li = document.createElement('li');
      li.textContent = value.language + ' · ' + value.query;
      li.dir = 'auto';
      dest.append(li);
    }
    get('coverage').textContent = window.CRLang.t('المعروض: ',"Showing ") + (page.total - page.remaining) + window.CRLang.t(' من '," of ") + page.total;
    nextPlanCursor = page.next_cursor;
    more.hidden = nextPlanCursor === null;
  } catch (e) { get('coverage').textContent = e.message; }
  finally {
    more.disabled = false;
    get('planning').querySelector('button').disabled = false;
  }
};
get('planning').addEventListener('submit', event => {
  event.preventDefault();
  const f = new FormData(event.target);
  nextPlanCursor = null;
  get('more-plans').hidden = true;
  planOptions = {mode:f.get('mode'),countries:[f.get('country')],city:f.get('city'),sector:f.get('sector'),service:f.get('service')};
  loadPlans(0, true);
});
get('more-plans').addEventListener('click', () => {
  if (planOptions && nextPlanCursor !== null) loadPlans(nextPlanCursor, false);
});
get('workbench').addEventListener('submit', async event => {
  event.preventDefault();
  const target = get('workbench-output');
  try {
    const output = await post('/api/workbench',{action:get('workbench-action').value,inputs:JSON.parse(get('workbench-input').value)});
    target.textContent = JSON.stringify(output,null,2);
  } catch (e) { target.textContent = e.message; }
});
get('review').addEventListener('submit', async event => {
  event.preventDefault();
  const dest = get('review-output');
  try { dest.textContent = JSON.stringify(await post('/api/review', JSON.parse(get('evidence').value)), null, 2); }
  catch (e) { dest.textContent = e.message; }
});
(async () => {
  try {
    const response = await fetch('/api/sources');
    const rows = await response.json();
    for (const value of rows) {
      const item = document.createElement('li');
      const link = document.createElement('a');
      link.href = value.official_url;
      link.rel = 'noopener noreferrer';
      link.textContent = value.id;
      item.append(link, ' · ' + value.status + ' · ' + value.scope);
      get('sources').append(item);
    }
  } catch { get('sources').textContent = window.CRLang.t('تعذّر عرض الموصلات',"Could not display connectors"); }
})();
