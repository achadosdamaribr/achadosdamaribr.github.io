// ===== Achado Lar – posts do estilo novo (22/12/2026) =====
// Arquivo "novos.gs" no projeto do publicador. Lê o fila.json que o robô do GitHub gera todo dia
// e acrescenta na aba Fila (status "agendar") o que ainda não estiver lá. publicarPendentes publica no horário.
// ligarNovos(): gatilho de hora em hora.  importarNovos(): roda uma vez na mão.
const URL_NOVOS = 'https://achadosdamaribr.github.io/posts/fila.json';

function importarNovos() {
  const res = UrlFetchApp.fetch(URL_NOVOS + '?t=' + Date.now(), { muteHttpExceptions: true });
  if (res.getResponseCode() !== 200) { log_('Novos', 'fila.json não abriu: ' + res.getResponseCode()); return 0; }
  const itens = JSON.parse(res.getContentText()).filter(it => !it.aguardar); // aguardar = falta o ok da Mariana
  const sh = ss_().getSheetByName('Fila');
  const tem = new Set(sh.getDataRange().getDisplayValues().slice(1)
    .filter(l => l[2] !== 'STORY FB+IG' && l[5] !== 'pausado').map(l => l[0] + ' ' + l[1]));
  let n = 0, mud = 0;
  // Se a legenda ou as imagens mudaram no fila.json, atualiza a linha que ainda não foi publicada.
  sh.getDataRange().getDisplayValues().forEach((l, i) => {
    if (i === 0 || l[5] !== 'agendar' || l[8].indexOf('estilo novo') !== 0) return;
    const it = itens.find(x => x.data === l[0] && x.hora === l[1]);
    if (!it || (l[4] === it.legenda && l[3] === it.imagens.join(','))) return;
    sh.getRange(i + 1, 4, 1, 2).setValues([[it.imagens.join(','), it.legenda]]); mud++;
  });
  if (mud) log_('Novos', mud + ' post(s) atualizados na fila');
  itens.forEach(it => {
    if (tem.has(it.data + ' ' + it.hora)) return;
    const [d, m, a] = it.data.split('/').map(Number);
    const quando = new Date(a, m - 1, d, Number(it.hora.split(':')[0]), Number(it.hora.split(':')[1]));
    if (quando < new Date()) return; // não publica nada atrasado
    sh.appendRow(['', '', it.redes || 'FB+IG', it.imagens.join(','), it.legenda, 'agendar', '', '', 'estilo novo: ' + (it.tema || '')]);
    sh.getRange(sh.getLastRow(), 1, 1, 2).setNumberFormat('@').setValues([[it.data, it.hora]]);
    n++;
  });
  // Série "achado nos detalhes": a capa também sai como story no mesmo dia.
  const temStory = new Set(sh.getDataRange().getDisplayValues().slice(1).filter(l => l[2] === 'STORY FB+IG').map(l => l[0] + ' ' + l[1]));
  itens.filter(it => it.story).forEach(it => {
    const [d, m, a] = it.data.split('/').map(Number), [h, mi] = it.story.hora.split(':').map(Number);
    if (temStory.has(it.data + ' ' + it.story.hora) || new Date(a, m - 1, d, h, mi) < new Date()) return;
    sh.appendRow(['', '', 'STORY FB+IG', it.story.imagem, '', 'agendar', '', '', 'story da série: ' + (it.tema || '')]);
    sh.getRange(sh.getLastRow(), 1, 1, 2).setNumberFormat('@').setValues([[it.data, it.story.hora]]);
    n++;
  });
  if (n) log_('Novos', n + ' post(s) do estilo novo na fila');
  return n;
}

function ligarNovos() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'importarNovos').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('importarNovos').timeBased().everyHours(1).create();
  importarNovos();
}
