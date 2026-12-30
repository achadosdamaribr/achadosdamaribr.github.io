// ===== Achado Lar – largada pontual da produção (30/12/2026) =====
// Arquivo "disparar.gs" no projeto do publicador. O GitHub atrasa o horário marcado (00h40 virou ~8h).
// Este gatilho do Google dá a largada às 00h40 pedindo ao GitHub para rodar a produção na hora.
// Precisa de GITHUB_TOKEN na aba Config (token do GitHub com permissão "Actions: Read and write" só no repositório do site).
// O horário marcado no GitHub continua como reserva: se o post do dia já existir, ele não faz nada.
const REPO_PRODUCAO = 'achadosdamaribr/achadosdamaribr.github.io';

function dispararProducao() {
  const token = cfg_('GITHUB_TOKEN');
  if (!token) { log_('Produção', 'sem GITHUB_TOKEN na aba Config: largada pelo horário do GitHub'); return; }
  const res = UrlFetchApp.fetch('https://api.github.com/repos/' + REPO_PRODUCAO + '/actions/workflows/producao.yml/dispatches', {
    method: 'post', muteHttpExceptions: true, contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json' },
    payload: JSON.stringify({ ref: 'main' })
  });
  const ok = res.getResponseCode() === 204;
  log_('Produção', ok ? 'largada dada no GitHub' : 'GitHub recusou: ' + res.getResponseCode() + ' ' + res.getContentText().slice(0, 200));
}

function ligarDisparo() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'dispararProducao').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('dispararProducao').timeBased().everyDays(1).atHour(0).nearMinute(40).create();
}
