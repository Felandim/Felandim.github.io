# Worker de placares do Brasileirão

O endpoint `GET /api/brasileirao/live` serve uma fotografia normalizada da Série A. Não consulta um fornecedor em resposta a visitas e não grava dados de visitantes. A configuração de produção oferece o Worker isolado via `workers.dev`, sem domínio próprio ou rota DNS. Até 2027-01-01T00:00:00Z o modo explícito `offseason` responde HTTP 200, `status:"idle"`, `reason:"season_ended"` e nenhuma partida: o calendário canônico de 2026 ficou completo (380/380), verificado no snapshot de 2026-12-03T12:00:22Z. Isso não é jogo simulado nem teste de coleta; a resposta não chama SportAPI, KV ou Durable Object e o Cron permanece desativado. O timestamp da resposta marca a emissão do estado vazio, não uma atualização de placar. Em 2027 ou se a verificação for inválida, retorna HTTP 503, sem dados, até uma configuração nova. Não prorrogue manualmente o estado sem verificar o próximo calendário. O modo local de fixture é sempre identificado como `fixture` e só responde em localhost/127.0.0.1:8787 quando tanto a etapa quanto a variável de fixture forem explicitamente definidas. Nunca use esse modo para medir latência ou mostrar placares de verdade.

## Teste local

Execute `node --test workers/brasileirao-live/test/index.test.mjs` a partir da raiz do repositório (Node 20+). Se o Wrangler já estiver disponível, execute `wrangler dev --config workers/brasileirao-live/wrangler.toml --port 8787 --var DEPLOYMENT_STAGE:test --var ENABLE_FIXTURE:true`. Faça uma leitura GET em `http://localhost:8787/api/brasileirao/live`. A resposta não fica em cache.

## Contrato v1

```json
{
  "version": 1,
  "source": { "id": "provider-id", "mode": "live" },
  "status": "live",
  "updated_at": "2026-12-03T01:30:00.000Z",
  "matches": [{
    "id": "match-id",
    "competition": "serie-a-br",
    "round": 38,
    "home": "Time A",
    "away": "Time B",
    "home_score": 1,
    "away_score": 0,
    "status": "live",
    "kickoff_at": "2026-12-03T01:00:00.000Z",
    "minute": 30
  }]
}
```

`status` do conjunto é `live` (há jogo em andamento ou intervalo), `idle` (sem jogo em andamento) ou `unavailable` (HTTP 503). Estados de jogo: `scheduled`, `live`, `halftime`, `finished`, `postponed`, `cancelled`. Quando o par casa/fora não é encontrado de forma inequívoca no calendário, `round` fica nulo: o placar pode ser exibido, mas não entra na tabela provisória. Valores de placar, início ou minuto que ainda não se aplicam ficam nulos; um jogo em curso ou concluído só é aceito com os dois placares. `updated_at` é o instante de atualização confirmada da fotografia; não deve ser renovado apenas porque o Worker respondeu. O normalizador rejeita snapshots com idade superior a 120 s, timestamp no futuro acima da tolerância de 5 s, payload incongruente ou mais de 40 partidas. Preferências e visitantes não entram na chave do cache. O frontend não deve exibir dados de fixture e deve preservar a classificação oficial se não houver todos os jogos da rodada.

## Ativação posterior e cota

O adaptador SportAPI.ai usa somente [fixtures agregadas por data](https://sportapi.ai/docs), filtra a competição e descarta dados de outras ligas, campos extras e logotipos. Os [termos do fornecedor](https://sportapi.ai/terms) permitem uso no próprio site, mas não republicação da base bruta/concorrente. Verifique as regras vigentes antes de ativar e valide a latência durante uma partida real.

Para habilitar quando autorizado (não faça deploy apenas para testar fixture):

1. Confirme o ID numérico da Brazilian Série A na resposta oficial do fornecedor, carregue `SPORTAPI_API_KEY` como segredo do Worker, e adicione o namespace KV `LIVE_SNAPSHOTS` no ambiente de produção. Não exponha o segredo em código, variáveis versionadas, logs ou URLs.
2. No KV, publique em `brasileirao:rounds:v2` uma fotografia do calendário canônico, com `season`, `generated_at` ISO UTC da atualização real e `matches`. Formato de jogo: `{"round":38,"home":"Atlético-MG","away":"Vasco","kickoff_at":"2026-12-03T01:30:00Z","status":"scheduled","home_score":null,"away_score":null}`. Para finais oficiais, indique `status:"finished"` e os dois placares inteiros. O exemplo é ilustrativo. Use o horário UTC exato após verificar fonte e fuso; não invente horário/placar e não marque uma partida passada como final só pela data. A ingestão normaliza nomes e aliases explícitos; divergências de horário, pares duplicados e rodadas ambíguas não geram cobertura canônica. A fotografia pública vai somente em `brasileirao:live:v1`.
3. Defina `LIVE_MODE=live`, `LIVE_PROVIDER_ID=sportapi-ai`, `ENABLE_SPORTAPI_INGEST=true`, `SPORTAPI_LEAGUE_ID`, `SPORTAPI_SEASON` e `SPORTAPI_WINDOWS_JSON`. O formato das janelas é `[{"start":"2026-12-03T00:15:00Z","end":"2026-12-03T04:00:00Z","dates":["2026-12-03"]}]`. Use janelas futuras do calendário; adicione outra data somente quando necessário para cobertura de jogos que cruzem a data esperada pelo provedor. Datas e horário são UTC e precisam corresponder à temporada. Não deixe janelas sem fim.
4. Habilite uma única programação `* * * * *` e confirme o Durable Object SQLite de orçamento/ingestão, mantendo o mesmo nome lógico da conta. O Cron no Free só tem 10 ms de CPU, por isso despacha para o DO, sem baixar ou interpretar dados. O DO tem 30 s padrão de CPU ativa por HTTP; meça ambos em teste de rodadas reais. Depois, instale a rota de leitura em um hostname apropriado, sem alterar os DNS do GitHub Pages por inferência. A API já restringe origens de navegador ao hostname do site; CORS não é autenticação.
5. Verifique o snapshot enquanto houver uma partida real: atualização do status/placar, avanço/intervalo, fim da partida, latência versus fonte oficial e expiração dos dados ao ultrapassar o limite de idade. Teste e documente a ordem final da tabela provisória antes de exibi-la. Confirme cotas durante os picos antes de deixar o recurso ligado.

Em rodadas de vários dias, o placar atual vem apenas das datas configuradas na janela, e não de todas as datas da rodada a cada minuto. Final oficial da base tem precedência; na ausência dele, um resultado final já observado pelo provedor pode preencher outra data se chave de temporada/rodada/par de equipes e horário exato baterem. O DO armazena apenas esses finais canônicos, não o feed bruto, e só troca por um final mais recente. A cobertura inclui partidas futuras apenas se o calendário for verificável, atualizado há até sete dias, e o início ainda estiver no futuro. Não se completam jogos passados sem resultado nem chaves ambíguas: o frontend deve omitir a classificação se faltarem partidas ou houver qualquer jogo ao vivo com rodada desconhecida. O calendário precisa ser publicado e atualizado separadamente.

O Durable Object central reserva de forma atômica por janela de minuto UTC antes de cada chamada (inclusive falha) e aplica tetos conservadores de 900/dia e 6.300/mês contra limites [Free de 1.000/dia e 7.000/mês](https://sportapi.ai/pricing). Use uma única credencial dedicada autorizada; outros consumidores da mesma conta também consomem a cota. Uma janela de 180 min a 60 s usa 180 chamadas com uma data, ou 360 com duas datas, e até 180 gravações KV. Cinco horas todos os dias poderiam passar da cota mensal, então divida pelas janelas reais. Nenhum visitante consome cota do provedor, e falhas não disparam novas tentativas no mesmo minuto.

O Worker usa o [Cache API local ao datacenter](https://developers.cloudflare.com/kv/examples/cache-data-with-workers-kv/) por 12 s e faz no máximo uma leitura KV por tentativa sem cache. A KV é compartilhada globalmente, mas a [consistência é eventual](https://developers.cloudflare.com/kv/concepts/how-kv-works/): alterações podem levar 60 s ou mais a aparecer em outras regiões, incluindo cache de ausências; `cacheTtl:30` não é garantia de latência, e a leitura adiciona até 12 s de cache do Worker e até 5 s no navegador ao servir uma resposta válida. A verificação de idade de 120 s em servidor e cliente é o corte, não promessa de reatividade; os testes unitários não medem propagação. O [plano Free aceita DO com SQLite](https://developers.cloudflare.com/durable-objects/platform/pricing/), mas não DO legado KV. Verifique carga real e disponibilidade perto de jogos simultâneos. Os [limites da KV](https://developers.cloudflare.com/kv/platform/limits/) e [Workers Free](https://developers.cloudflare.com/workers/platform/limits/) são compartilhados com os demais usos da conta. Retire ou volte a desabilitar a API se ela não cumprir a idade máxima de dados. A configuração não cria conta, rota de domínio próprio, Cron ou serviço pago.

## Exportador local de calendário

A partir da raiz, rode `python3 workers/brasileirao-live/export_schedule.py`. O comando lê `data/serie_a_2026.json` e imprime um plano JSON em stdout; não escreve na Cloudflare nem no repositório. Por padrão, `calendar_snapshot_at` / `calendar.generated_at` vêm do último commit que alterou o arquivo, não da hora da exportação. O exportador recusa arquivo não comitado no modo padrão. Para outra temporada, informe `--input` e `--season`; `--snapshot-at` só deve ser usado com um carimbo de origem verificado. `--as-of` é destinado a testes e auditoria, não para reativar partidas passadas.

- Se `seed_required` for falso, mantenha o Worker desabilitado: `calendar` será `null` e `sportapi_windows_json` será `"[]"`. Não publique fixture de demonstração para preencher a lacuna.
- Se for verdadeiro, confira os jogos com a fonte canônica antes de publicar `calendar` na chave `brasileirao:rounds:v2` e usar a string `sportapi_windows_json` em `SPORTAPI_WINDOWS_JSON`. A fonte deve ter sido atualizada há até sete dias. Registros passados sem prova suficiente de resultado ficam sem placar. Como esse arquivo não traz estado final, placares canônicos só entram como finais após quatro horas completas entre o início confirmado e o carimbo do próprio arquivo (não entre início e exportação). Confirme se houver jogo suspenso ou corrigido.
- Datas e horários da fonte são interpretados em `America/Sao_Paulo`. Horário ausente, inválido ou `00:00` não cria janela. Os próximos 14 dias recebem janelas de 15 min antes a 150 min depois de cada partida futura; janelas sobrepostas são consolidadas, com até duas datas quando houver mudança de data entre São Paulo e UTC, até 40 janelas de 8 h e no máximo 4.900 caracteres. Use ambas as datas só enquanto houver incerteza sobre a base de datas do provedor. A contagem `windows_omitted` indica que é preciso atualizar o plano antes das janelas que não couberam.

Para verificar a transformação local, rode `python3 -m unittest discover -s workers/brasileirao-live/test -p test_export_schedule.py`.
