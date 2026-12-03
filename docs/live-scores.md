# Placares ao vivo no site

A página inicial usa a classificação estática quando o feed está desativado ou indisponível. Por padrão, `LIVE_ENDPOINT` em `brasileirao_2026/build.py` fica vazio: não são publicados o painel nem seus recursos e o navegador não consulta o endpoint.

## Ativação

1. Verifique primeiro o provedor, o direito de exibição pública, o fuso, a cobertura e a coleta real do Worker. Não configure dados de teste como produção.
2. Preencha `LIVE_ENDPOINT` com o caminho HTTPS do endpoint, como `/api/brasileirao/live`. Para outro host, o Worker deve autorizar a origem pública no CORS. Não coloque chaves, credenciais ou parâmetros no endereço.
3. Regenere o site pelo build habitual e teste a página servida. Confirme o tipo JavaScript do módulo `brasileirao-live.mjs`, o status do GET e a ausência de erros do navegador.
4. Se for preciso reverter, deixe `LIVE_ENDPOINT` vazio e gere novamente o HTML.

## Contrato

- Resposta JSON v1: `version: 1`, `source.mode: "live"`, `status: "live" | "idle"`, `updated_at` com ISO 8601 e fuso, lista `matches`.
- A partida usa `competition: "serie-a-br"`, `round` numérica (ou `null` quando desconhecida), `home`, `away`, `home_score`, `away_score`, `status`, `kickoff_at` e `minute` opcional. A caixa mostra exclusivamente `live` e `halftime`.
- O painel rejeita dados de simulação e dados com mais de três minutos. A consulta ocorre apenas com a página visível. Sem jogo em andamento, a frequência diminui.
- A classificação provisória exige a rodada completa com 10 partidas únicas para cada rodada em andamento, confrontos correspondentes à base do site e conciliação dos placares já consolidados. Jogos em andamento sem rodada identificada ou dados incompletos suprimem a projeção sem substituir a tabela oficial.

## Testes locais

```bash
node --test tests/test_brasileirao_live.mjs
```

Os testes usam dados simulados localmente. Para validar produção é necessário observar o endpoint e o site durante um jogo real.
