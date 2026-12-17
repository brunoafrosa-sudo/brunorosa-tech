# API do Mercado Livre no Radar de Ofertas BR

Documentação da integração feita em 17/12/2026. Fica em `docs/` (e não em `afiliados/`) de propósito: a pasta
`afiliados/` é publicada como site e esta documentação não deve ficar pública.
**Nenhum segredo está neste arquivo.** Client ID e Client Secret ficam só no DevCenter do ML, no gerenciador de
senhas e nos secrets do GitHub (`ML_CLIENT_ID`, `ML_CLIENT_SECRET`).

## Status
- App "Radar de Ofertas BR Curadoria" criado no DevCenter em 10/12 e **aprovado (Produção)** em 17/12.
- Redirect URI: `https://radardeofertasbr.brunorosa.tech`.
- Fluxos OAuth ligados: Authorization Code, Client Credentials, Refresh Token. PKCE desligado.
- Unidade de negócio: só Mercado Livre. Permissões em Leitura ("Usuários" é fixo em Leitura e escrita).
- Sem tópicos de notificação e sem URL de callback.

## O que a API entrega (testado em 17/12)
| Endpoint | Resultado |
|---|---|
| `POST /oauth/token` (client credentials ou authorization code) | 200 |
| `/trends/MLB`, `/trends/MLB/{categoria}` | 200, palavras em alta |
| `/highlights/MLB/category/{cat}` | 200, mais vendidos (ids de produto de catálogo) |
| `/products/search`, `/products/{id}` | 200, nome e atributos, **sem preço** |
| `/sites/MLB/search` | **403**, também com token de usuário |
| `/products/{id}/items` | **403** ("UNAUTHORIZED"), também com token de usuário |

Conclusão: o bloqueio é de política do ML para este app. A API **não substitui** a checagem de preço, frete,
vendas e reputação na página do anúncio. Ela serve para **sugerir candidatos**.

## Workflows (GitHub Actions)
- `.github/workflows/ml-candidatos.yml`: roda **todo dia às 7h de Brasília** (10:00 UTC) e manualmente. Gera
  `candidatos.md` com tendências e até 5 mais vendidos por categoria de topo, no resumo da execução e no artefato
  `candidatos` (14 dias). Exclui Veículos, Imóveis, Serviços e Carros. Itens com cara de passo 0
  (antiparasitário, seringa, vale digital) saem marcados. Exemplo: `candidatos-exemplo-2026-12-17.md`.
- `.github/workflows/ml-api-teste.yml`: teste manual dos endpoints. Aceita o input `code` para trocar um código de
  autorização por token de usuário (Authorization Code). Tokens nunca são impressos nem guardados.

A lista é só ponto de partida. Cada candidato é buscado no hub pelo nome, e as regras de conformidade (passo 0),
vantagem real, comissão como desempate, legenda padrão e etiqueta de afiliado continuam as mesmas.

## Revisão de segurança (17/12)
- Secrets só no GitHub Actions (repositório privado), mascarados nos logs; token pedido com parâmetros no corpo
  do POST, como a documentação do ML recomenda; token do teste de usuário não foi guardado.
- A nota de segurança do app no DevCenter está em 70. Não há painel de segurança separado: ela vem do próprio
  formulário do app (fluxos, PKCE, permissões).
- Possíveis melhorias, **não aplicadas por decisão do Bruno**: desmarcar Authorization Code e Refresh Token (o
  fluxo diário só usa Client Credentials) ou ligar o PKCE. Mudar o app em Produção pode mandá-lo de volta à revisão.
- Para revogar o acesso de teste do usuário: Mercado Livre > Minha conta > Segurança > Aplicativos conectados.

## Pendências
- Mesclar a lista diária com a listagem de lojas de shoppings (arquivo local do Bruno, ainda não enviado).
