# Worker de placares do Brasileirão

O endpoint `GET /api/brasileirao/live` serve uma fotografia normalizada da Série A. Não consulta um fornecedor em resposta a visitas e não grava dados de visitantes. O modo inicial é `disabled` (HTTP 503, sem partidas), sem rota pública configurada. O modo local de fixture é sempre identificado como `fixture` e só responde em localhost/127.0.0.1:8787 quando tanto a etapa quanto a variável de fixture forem explicitamente definidas. Nunca use esse modo para medir latência ou mostrar placares de verdade.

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
2. No KV, grave em `brasileirao:rounds:v1` um JSON `{"season":2026,"matches":[{"round":38,"home":"Atlético-MG","away":"Vasco"}]}` derivado do calendário confiável do site. O exemplo é ilustrativo. A ingestão normaliza nomes e aliases explícitos, nunca adivinha rodadas ou substitui a classificação oficial. A fotografia pronta vai somente em `brasileirao:live:v1`.
3. Defina `LIVE_MODE=live`, `LIVE_PROVIDER_ID=sportapi-ai`, `ENABLE_SPORTAPI_INGEST=true`, `SPORTAPI_LEAGUE_ID`, `SPORTAPI_SEASON` e `SPORTAPI_WINDOWS_JSON`. O formato das janelas é `[{"start":"2026-12-03T00:15:00Z","end":"2026-12-03T04:00:00Z","dates":["2026-12-03"]}]`. Use janelas futuras do calendário; adicione outra data somente quando necessário para cobertura de jogos que cruzem a data esperada pelo provedor. Datas e horário são UTC e precisam corresponder à temporada. Não deixe janelas sem fim.
4. Habilite uma única programação `* * * * *` e confirme o Durable Object SQLite de orçamento, mantendo o mesmo nome lógico da conta. Depois, instale a rota de leitura em um hostname apropriado, sem alterar os DNS do GitHub Pages por inferência. A API já restringe origens de navegador ao hostname do site; CORS não é autenticação.
5. Verifique o snapshot enquanto houver uma partida real: atualização do status/placar, avanço/intervalo, fim da partida, latência versus fonte oficial e expiração dos dados ao ultrapassar o limite de idade. Teste e documente a ordem final da tabela provisória antes de exibi-la. Confirme cotas durante os picos antes de deixar o recurso ligado.

O Durable Object central reserva de forma atômica por janela de minuto UTC antes de cada chamada (inclusive falha) e aplica tetos conservadores de 900/dia e 6.300/mês contra limites [Free de 1.000/dia e 7.000/mês](https://sportapi.ai/pricing). Use uma única credencial dedicada autorizada; outros consumidores da mesma conta também consomem a cota. Uma janela de 180 min a 60 s usa 180 chamadas com uma data, ou 360 com duas datas, e até 180 gravações KV. Cinco horas todos os dias poderiam passar da cota mensal, então divida pelas janelas reais. Nenhum visitante consome cota do provedor, e falhas não disparam novas tentativas no mesmo minuto.

O Worker usa o [Cache API local ao datacenter](https://developers.cloudflare.com/kv/examples/cache-data-with-workers-kv/) por 12 s e faz no máximo uma leitura KV por tentativa sem cache. A KV é compartilhada globalmente, mas sua consistência é eventual; os testes unitários não medem propagação. Os [limites da KV](https://developers.cloudflare.com/kv/platform/limits/) e [Workers Free](https://developers.cloudflare.com/workers/platform/limits/) são compartilhados com os demais usos da conta. Retire ou volte a desabilitar a API se ela não cumprir a idade máxima de dados. Nenhuma conta, rota, cron ou serviço pago é criado por estes arquivos.
