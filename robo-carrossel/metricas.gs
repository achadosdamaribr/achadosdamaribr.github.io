/**
 * Achado Lar – resultados de cada post (arquivo "metricas.gs" no projeto do publicador, 22/12/2026).
 * Usa cfg_, graph_, log_ e ss_ do Código.gs e URL_NOVOS do novos.gs. Todo dia de manhã atualiza a aba "Resultados" com os posts e Reels
 * do Instagram dos últimos 30 dias. Cada post é uma linha; a linha para de mudar depois de 30 dias.
 * Alcance, visualizações, salvamentos e envios precisam da permissão instagram_manage_insights no token.
 * Sem ela, essas colunas ficam vazias (vazio = ainda não medido, não é zero).
 * Rodar UMA vez: ligarMetricas.
 */
const ABA_RESULT = 'Resultados';
const CAB_RESULT = ['Data', 'Hora', 'Tipo', 'Tema / gancho', 'Loja', 'Dias no ar', 'Visualizações', 'Alcance', 'Curtidas',
  'Salvamentos', 'Envios', 'Comentários', 'Pediram CASA', '% salvou ou enviou', 'Link', 'ID'];

function atualizarMetricas() {
  const tok = cfg_('PAGE_TOKEN'), ig = cfg_('IG_USER_ID'), fuso = 'America/Sao_Paulo';
  let sh = ss_().getSheetByName(ABA_RESULT);
  if (!sh) {
    sh = ss_().insertSheet(ABA_RESULT);
    sh.getRange(1, 1, 1, CAB_RESULT.length).setValues([CAB_RESULT]).setFontWeight('bold');
    sh.setFrozenRows(1);
  }
  // Gancho de cada post do estilo novo: vem do fila.json do GitHub (compara o começo da legenda).
  const chave = t => String(t || '').replace(/\s+/g, ' ').trim().slice(0, 80), temas = {};
  try { JSON.parse(UrlFetchApp.fetch(URL_NOVOS + '?t=' + Date.now()).getContentText()).forEach(x => { temas[chave(x.legenda)] = x.tema; }); } catch (e) {}
  const linhas = {};
  if (sh.getLastRow() > 1) {
    sh.getRange(2, CAB_RESULT.length, sh.getLastRow() - 1, 1).getDisplayValues().forEach((v, i) => { linhas[v[0]] = i + 2; });
  }
  const midias = (graph_('get', '/' + ig + '/media', {
    fields: 'id,caption,timestamp,media_type,media_product_type,permalink,like_count,comments_count', limit: 50, access_token: tok
  }).data || []).filter(m => Date.now() - new Date(m.timestamp).getTime() < 30 * 24 * 3600 * 1000).reverse();
  let semInsights = '';
  midias.forEach(m => {
    const v = {};
    if (!semInsights) {
      try {
        (graph_('get', '/' + m.id + '/insights', { metric: 'views,reach,saved,shares', access_token: tok }).data || [])
          .forEach(x => { v[x.name] = x.values && x.values[0] ? x.values[0].value : ''; });
      } catch (e) { if (/permission|#10\b|#200\b/i.test(e.message)) semInsights = e.message; }
    }
    let casa = 0;
    if (m.comments_count > 0) {
      try {
        casa = (graph_('get', '/' + m.id + '/comments', { fields: 'text', limit: 50, access_token: tok }).data || [])
          .filter(c => /\b(casa|quero)\b/i.test(c.text || '')).length;
      } catch (e) { casa = ''; }
    }
    const leg = m.caption || '', d = new Date(m.timestamp);
    const loja = /#achadosmercadolivre/i.test(leg) ? 'Mercado Livre' : /#achadosmagalu/i.test(leg) ? 'Magalu' : /#achados(da)?shopee/i.test(leg) ? 'Shopee' : '';
    const taxa = v.reach > 0 ? ((v.saved || 0) + (v.shares || 0)) / v.reach : '';
    const num = x => (x === undefined || x === null ? '' : x);
    const linha = ["'" + Utilities.formatDate(d, fuso, 'dd/MM/yyyy'), "'" + Utilities.formatDate(d, fuso, 'HH:mm'),
      m.media_product_type === 'REELS' ? 'Reel' : m.media_type === 'CAROUSEL_ALBUM' ? 'Carrossel' : 'Foto',
      temas[chave(leg)] || leg.split('\n')[0].slice(0, 80), loja, Math.floor((Date.now() - d.getTime()) / 86400000),
      num(v.views), num(v.reach), num(m.like_count), num(v.saved), num(v.shares), num(m.comments_count), casa, taxa, m.permalink, "'" + m.id];
    const r = linhas[m.id] || sh.getLastRow() + 1;
    sh.getRange(r, 1, 1, linha.length).setValues([linha]);
    sh.getRange(r, 14).setNumberFormat('0.0%');
  });
  log_('Resultados', midias.length + ' posts atualizados' + (semInsights ? ' (sem alcance: falta a permissão instagram_manage_insights)' : ''));
}

function ligarMetricas() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'atualizarMetricas').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('atualizarMetricas').timeBased().everyDays(1).atHour(8).create();
  atualizarMetricas();
}
