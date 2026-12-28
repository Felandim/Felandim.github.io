# Placares ao vivo no site

A página inicial preserva a classificação oficial e só mostra a caixa com jogos em andamento. Em /brasileirao/ao-vivo.html, o leitor vê mensagens diferentes para ausência de jogos, dados desatualizados e serviço indisponível. O modo fica em LIVE_MODE, em ao-vivo.js; em "preseason" a página dedicada exibe um estado informativo e a caixa da página inicial continua oculta. Não há consulta ao Worker nem à SportAPI nesses dois pontos. O endereço público permanece em WORKER_URL para futura reativação.

## Ativação e rollback

Para 2027, confirme as datas e os horários oficiais e configure a coleta e a base local da nova temporada sem alterar os históricos de 2026. Verifique a licença do provedor, a cobertura e a resposta real do Worker com o Origin de produção antes de mudar LIVE_MODE para "live". A URL é HTTPS, sem credenciais. Confirme o tipo JavaScript do módulo brasileirao-live.mjs, o GET, o CORS e o estado apresentado no site. Para reverter, volte LIVE_MODE para "preseason" (ou deixe WORKER_URL vazio para desativar a fonte). Atualize a mensagem estática da página dedicada e as versões de ao-vivo.js na página inicial e na dedicada. O Worker mantém seu limite de validade de 2026; o site não depende de uma resposta dele na pré-temporada.

## Contrato e salvaguardas

- JSON version:1 e source.mode:live. Jogos usam competition:serie-a-br, round numérica ou null, home, away, home_score, away_score, status, kickoff_at e minute opcional. Só live e halftime aparecem na lista.
- Não se aceitam simulações, dados indisponíveis ou mais de três minutos de atraso. A consulta ocorre somente com a página visível; reduz a frequência quando não há jogos.
- O estado de temporada encerrada só vem do Worker com a fonte official-calendar e a razão season_ended explícita. Não se deduz calendário a partir de um erro de rede.
- Para a projeção, a página carrega a lista oficial local data/serie_a_2026.json apenas quando há jogo em andamento. A rodada deve conter os 10 confrontos, datas coerentes e placares finalizados idênticos aos já contados na base. Sem reconciliação, ficam os placares e a tabela oficial, sem projeção. Troque o arquivo-base quando mudar a temporada.

## Testes

Use node --test tests/test_brasileirao_live.mjs. São testes com dados locais; o estado real de jogos em andamento depende de observar o provedor durante uma partida.
