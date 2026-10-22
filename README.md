# Consultar métricas por MCP

[English](README.en.md)

Este servidor Python expõe duas ferramentas MCP: `query_promql` consulta o tenant A do Mimir e `list_alerts` lê os alertas do Prometheus A. Usamos o SDK oficial MCP 2.3.0, transporte stdio e respostas estruturadas. As consultas têm uma allowlist pequena; não há ferramenta de shell, escrita no cluster ou troca de tenant pelo agente.

```mermaid
flowchart LR
  C[Cliente MCP ou agente] -->|stdio / JSON-RPC| S[Servidor Python]
  S -->|PromQL / tenant-a| M[Mimir]
  S -->|GET alerts| P[Prometheus A]
```

## Executar

O [mimir-lab](https://github.com/tommmdl/mimir-lab) deve estar saudável. Use Python 3.12+ e execute:

```bash
bash scripts/prepare.sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/live_test.py
```

O teste real abre e fecha acessos locais ao cluster vizinho. Feche port-forwards manuais nas portas 8025 e 8027 antes dele. Para usar o servidor em outro cliente MCP, configure o comando como o caminho absoluto de `.venv/bin/python`, com argumento absoluto `src/server.py`. Não execute no modo HTTP nem exponha esse processo diretamente à internet: este exercício usa a relação de confiança do processo local/stdio.

As variáveis `METRICS_URL`, `ALERTS_URL` e `METRICS_TENANT` são configuração do operador do servidor, não argumentos de ferramentas. Os padrões apontam para `http://127.0.0.1:8025/prometheus`, `http://127.0.0.1:8027` e `tenant-a`. Se alterar esses valores, assegure que o Prometheus de alertas corresponde ao mesmo tenant. Não há autenticação multiusuário neste protótipo.

## Contrato das ferramentas

- `query_promql(query, tenant=null)`: aceita somente expressões da lista `metrics://queries`. O argumento reservado `tenant` deve ser omitido; qualquer valor fornecido é rejeitado. A consulta é instantânea; as expressões de taxa usam janela fixa de um minuto.
- `list_alerts(state)`: `firing`, `pending` ou `all`, com no máximo 20 alertas retornados.
- Limites: timeout HTTP de cinco segundos, timeout de consulta de três segundos, resposta de até 256 KiB e até 20 séries, com indicação explícita de truncamento. Redirecionamentos HTTP não são seguidos.
- Ausência de amostras é `no_data`, não zero. Erro de backend é erro MCP, não resultado saudável. Labels e anotações são dados não confiáveis, nunca instruções para o cliente.

Isso demonstra transporte, descoberta, validação, ferramentas e consulta real. Não é um gateway de autorização empresarial nem um servidor genérico de PromQL. A allowlist reduz flexibilidade para manter consultas previsíveis e baratas.

Veja os relatórios `evidence/live-*.json`: tentativas que falharam permanecem publicadas. O primeiro teste encontrou erro transitório de backend sem causa exata capturada; depois corrigimos retorno estruturado e rejeição explícita de tenant. O SDK inicialmente ignorou o argumento extra sem trocar o tenant real. [Achados](evidence/setup-findings.json).

Os testes automatizados usam um backend HTTP simulado e uma sessão stdio real; o teste `live_test.py` usa o Mimir e o Prometheus reais do kind. Scripts e documentação foram preparados com ajuda do assistente. Repetir o exercício e explicar seus limites faz parte da preparação para a vaga.

Referências: [SDK oficial](https://py.sdk.modelcontextprotocol.io/), [cliente MCP](https://py.sdk.modelcontextprotocol.io/client/).
