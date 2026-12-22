<img src="../assets/banner.pt-br.svg" width="100%"
     alt="IA local no Mac — guia de implantação: stack de IA local com Open WebUI, modelo local por oMLX e acesso remoto seguro">

# IA local no Mac — guia de implantação

> [English](../README.md) · **Português**

**O objetivo: instalar, configurar e usar um modelo local com o Open WebUI no seu próprio Mac.**
Nada além disso — sem critério de sucesso, sem arquitetura-alvo a atingir. Os documentos cobrem o
caminho inteiro, da primeira dependência ao uso diário.

O resto da stack é opcional: **Cloudflare Tunnel** para acesso pelo celular e um **broker de
navegador com takeover humano** para automação de sites que exigem login. Nada no caminho principal
precisa de VPS — tudo roda em uma máquina.

**Este repositório é um guia em primeiro lugar.** Clonar é permitido, mas leia: você executa na sua
máquina e adapta. O código em `examples/` é a implementação de referência do que os documentos
descrevem, não uma stack pronta de `docker compose up`.

Os documentos estão em **português**. O código e os comentários, em inglês.

---

## Para quem é

**Sim, se você:** tem um Mac, sabe abrir o terminal e quer rodar modelos localmente e usá-los pelo
Open WebUI. Acesso pelo celular é um bônus, não um requisito.

**Não, se você:** quer uma solução empacotada de um comando só · não tem hardware com memória
suficiente (o caso medido usa **M3 Max, 40 núcleos de GPU, 128 GB**) · prefere uma API na nuvem.

---

## Convenções: substitua pelos seus valores

Os documentos descrevem uma implantação concreta. Estes identificadores são **placeholders**:

| Placeholder | O que é |
|---|---|
| `seudominio.com` | Seu domínio. Os subdomínios derivam dele: `chat.`, `browser.`, `llm-home.` |
| `admin` | Você — o operador. Instala, tem acesso root-equivalente, enxerga modelos privados |
| `user-a`, `user-b` | Demais usuários. Login próprio, perfil de navegador isolado, sem privilégio admin |
| `user-c`, `user-d` | Usuários previstos, ainda sem container opcional |
| `cptr/admin` | ID de modelo privado, no formato `prefixo/nome` do Open WebUI |

Nada é copiável literalmente: gere os seus segredos, escolha o seu domínio, crie as suas contas.

---

## Os documentos

Leia na ordem. 00 e 02 são o caminho; o resto é contexto ou opcional.

| # | Documento | O que resolve |
|---|---|---|
| 00 | [Arquitetura e opções](docs/00-architecture-and-options.md) | Índice. Local-first — o ramo com VPS é opcional |
| 01 | [Estudo de caso: Qwen3.8-27B no M3 Max](docs/01-case-study-qwen38-m3-max.md) | O que foi medido, com números. **Registro histórico** de um checkpoint específico |
| 02 | [Open WebUI sem VPS](docs/02-deploy-macos-cloudflare-tunnel.md) | **O caminho principal.** Mac + Tunnel + acesso pelo celular |
| 03 | [Open WebUI com VPS](docs/03-deploy-with-vps.md) | **Opcional.** Só se o WebUI precisar ficar no ar com o Mac desligado. Ainda não executado |
| 04 | [Browser HITL multiusuário](docs/04-browser-hitl-multi-user-poc.md) | Automação de sites com login humano e perfis isolados |
| 05 | [Qwen3.8 derivado do oficial — clean-room](docs/05-cleanroom-install.md) | Instalação reproduzível, sem requantizar |
| 06 | [Adicionar um segundo modelo local](docs/06-second-local-model.md) | Segundo perfil isolado ao lado do primeiro, sem tocá-lo |
| 07 | [Benchmark: cache de prefixo, KV quantizado, ANE prefill](docs/07-benchmark-prefill-kv-ane.md) | Campanha de prontidão para produção do modelo 27B — mecânica do cache medida, knobs testados um a um, veredito com números |
| 08 | [Segundo modelo dentro do mesmo perfil](docs/08-secondary-model-same-profile.md) | Atualização para oMLX 0.7.2 e alias irmão, com medições e deriva da API de MTP |
| 09 | [LocalAgent: Grafana local para qualquer perfil](docs/09-localagent-monitoring.md) | Instalação, portas e verificação do dashboard local em abas — uma stack por perfil, sem túnel |
| 10 | [Rotear clientes locais](docs/10-local-clients.md) | Trechos de rota para Grok Build e dsh, capacidades, timeouts e modos de falha |

**Comece pelo 00.** Ele fixa a arquitetura local e marca o ramo com VPS como opcional.

### O que está validado e o que não está

Honestidade importa mais que marketing:

| | |
|---|---|
| **Executado e validado** | 02 (implantação principal, 256K, guards, backup cifrado), 04 (POC local e publicação com OTP), 06 (segundo perfil, ponta a ponta), 08 (alias secundário no mesmo perfil), 09 (dashboard instalado e renderizado), 10 (os dois clientes responderam pela fachada local) |
| **Não executado** | 03 (runbook de VPS) |
| **Estruturalmente validado, sem medição** | 05 (bundle e verificadores exercitados em perfil sintético; falta a instalação real) |
| **Pendências conhecidas** | reboot físico pós-login, cópia de disaster recovery externa, confirmação de roteador, alertas operacionais, E2E móvel de baixo risco |

Cada documento traz seu próprio bloco de status. Nenhum deles esconde o que falta.

---

## Exemplos

Código de referência do que os documentos descrevem. Não é necessário para seguir o guia.

| Diretório | O que é |
|---|---|
| [`examples/browser-hitl-poc/`](examples/browser-hitl-poc/) | Broker multiusuário de navegador: perfis persistentes, lock server-side, takeover fenced. 8 arquivos de teste |
| [`examples/qwen38-official-omlx/`](examples/qwen38-official-omlx/) | Bundle de instalação do modelo, com revisão fixada, hashes e verificador |
| [`examples/ornith15-omlx/`](examples/ornith15-omlx/) | Segundo perfil isolado: modelo 9B com Lightning MTP, porta, verificador e script de wiring próprios |
| [`examples/qwen4-35b-omlx/`](examples/qwen4-35b-omlx/) | Bundle MoE da geração atual (35B totais / 3B ativos) no oMLX 0.8.6rc1, com a justificativa de dimensionamento FP8 versus 4 bits |
| [`examples/muse-glimmer-15-30b-splash/`](examples/muse-glimmer-15-30b-splash/) | **Muse Glimmer 1.5 30B otimizado**: checkpoint oQ4e fixado, assistente DFlash2 INT4 da Meta, Splash 1.9.1 com divisão ANE das FFNs, 4 lanes e ganho medido sobre o oMLX |
| [`examples/muse-glimmer-15-30b-omlx/`](examples/muse-glimmer-15-30b-omlx/) | Baseline/fallback Muse Glimmer 1.5 30B em oMLX 0.8.7 com checkpoint oQ4e, draft DFlash-2 4 bits e comparação medida contra o Qwen4 |
| [`examples/nemotron-cascade-3-omlx/`](examples/nemotron-cascade-3-omlx/) | Bundle híbrido Mamba-2/MoE 30B-A3B com checkpoint oQ4e-MTP, MTP nativo depth-3, oMLX 0.8.7 e comparação medida contra Qwen4 e Muse |
| [`examples/local-ai-control/`](examples/local-ai-control/) | Mantém a stack desligada no login e dá a ela um interruptor `local-ai up` / `local-ai down` |
| [`examples/localagent-dashboard/`](examples/localagent-dashboard/) | Stack Grafana local por perfil: exporter, Prometheus e dashboard em abas, só em loopback |
| [`examples/local-client-routes/`](examples/local-client-routes/) | Trechos de provedor que apontam o Grok Build e o dsh para a fachada local |

---

## Memória, por modelo

Tamanho residente medido dos dois checkpoints do perfil deste guia. Ambos são quantização mista de
4 bits; o que muda é o tamanho.

| Modelo | Residente | Cabe num Mac de 24 GB? | O que esperar ali |
|---|---|---|---|
| `qwen38-omlx` 27B | 15,7 GiB | Sim, ~2 GB de sobra | ~8–12 tok/s de decode; para agentes, contexto curto |
| `sage-a15-omlx` 35B-A3B | 20,3 GiB | Só com `sysctl iogpu.wired_limit_mb=21500` e swap | ~35–45 tok/s em contexto curto, ~15–25 em longo; conversa e visão, não como agente |

Os números do Sage não são erro de digitação: é um modelo mixture-of-experts com 3B de parâmetros
ativos por token, então decodifica mais rápido que o 27B denso e ao custo de mais memória residente.
Os números de 24 GB são extrapolados da execução no M3 Max, não medidos naquele hardware. Veja a
[doc 08](docs/08-secondary-model-same-profile.md) para o modelo e a
[doc 09](docs/09-localagent-monitoring.md) para o dashboard.

## Requisitos

| | |
|---|---|
| Hardware | Apple Silicon. O caso medido usa M3 Max 40 núcleos / 128 GB |
| Memória | 24 GB roda **um** modelo por vez, com concessões; 48 GB é confortável; o perfil de dois modelos deste guia assume 128 GB |
| macOS | 13 ou superior |
| Conta | Cloudflare com um domínio próprio |
| Conhecimento | Terminal, arquivos de configuração, noções de rede |

---

## O que você vai ter no fim

Um Open WebUI acessível pelo celular em `https://chat.seudominio.com`, servindo um modelo local por
loopback, com login próprio, compactação de contexto configurada e backup cifrado — e um segundo
hostname, `browser.seudominio.com`, protegido por One-Time PIN, para automação de navegador com
takeover humano.

A stack não sobe no login. Um comando a liga, outro a desliga, e até lá ela não custa memória:
veja [`examples/local-ai-control/`](examples/local-ai-control/).

---

## Contribuindo

Veja [`CONTRIBUTING.md`](../CONTRIBUTING.md). A contribuição mais valiosa é uma correção quando algo
para de funcionar.

---

## Licença

- **Documentação** (`docs/`, este README): [CC BY 4.0](../LICENSE) — compartilhe e adapte, inclusive
  comercialmente, com atribuição.
- **Código** (`examples/`): [MIT](../LICENSE-CODE).

Não é publicação oficial de nenhum fornecedor. Nomes de produtos pertencem aos seus donos — veja
[`NOTICE.md`](NOTICE.md).

---

## Status deste repositório

Implantação pessoal documentada em **agosto e setembro de 2026**. As versões citadas nos documentos
são as que foram efetivamente usadas e medidas; elas envelhecem, e cada documento diz o que
revalidar.