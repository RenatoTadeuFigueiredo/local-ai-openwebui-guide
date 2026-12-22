# Muse-Glimmer-1.5-30B no M3 Max — perfil isolado com Splash

> [English](../../../examples/muse-glimmer-15-30b-splash/README.md) · **Português**

**Data de referência:** 23 de dezembro de 2026
**Hardware medido:** MacBook Pro com Apple M3 Max, GPU de 40 núcleos e 128 GB de memória unificada
**Sistema/runtime:** macOS 27.3, Splash `1.9.1`
**Modelo local:** `muse-glimmer-15-30b` (ID de fio; modelo carregado `local/muse-glimmer-15-30b`)
**API:** `http://127.0.0.1:8088/v1`

Este bundle roda o mesmo checkpoint fixado `Muse-Glimmer-1.5-30B-oQ4e` do perfil oMLX, mas sob o
**Splash `1.9.1`** — motor de inferência específico para Apple silicon, com decodificação
especulativa DFlash2, kernels Metal por arquitetura e divisão das FFNs pelo Neural Engine durante o
prefill. É o caminho de otimização do Muse Glimmer: o perfil oMLX `0.8.7` continua em
`examples/muse-glimmer-15-30b-omlx/` como baseline e fallback. Ambos servem o mesmo ID na porta
`8088`; rode apenas um por vez.

```text
mlx-community/Muse-Glimmer-1.5-30B-oQ4e
@ a1db109ecb5c61a0d95db69aa093311d5c7a0165
```

```text
meta-models/Muse-Glimmer-1.5-30B-INT4-assistant
@ 1966a87abdb368b106ae19d1382667ecf6d0b928
```

O alvo é a quantização mista `oQ4e` 4/5/6 bits usada no bundle anterior. O draft é o assistente
DFlash2 INT4 empacotado da própria Meta (`quant_method: fractional_q4`, códigos de 4 bits, grupo
256, 5 camadas), não uma conversão comunitária re-quantizada.

---

## 1. Por que Splash

O oMLX `0.8.7` tem patch `qwen35_q4_mlp` de prefill para Muse Glimmer, mas o caminho ANE fica
restrito a outras famílias; no M3 Max o modelo denso de 30B fazia prefill a 158 tok/s (30k) e
decode de 15 tok/s em contexto longo. O Splash é construído em torno das formas do Muse Glimmer:

- **Divisão das FFNs no Neural Engine**: o FFN dos chunks de prefill é dividido entre GPU e ANE.
  A calibração neste M3 Max mediu 36,9 ms por camada FFN de 1024 linhas com a divisão contra 63,2
  ms só na GPU (~1,7× nessa parte); share 0,51 para chunks de 512 linhas e 0,62 em dois passos a
  partir de 1024.
- **Atenção de janela deslizante e camadas globais NoPE** com kernels dedicados; as 39 camadas
  locais não constroem máscaras completas.
- **DFlash2** com rascunho multi-linha (até 8 linhas/ciclo), 3,4–7,6 tokens/ciclo medidos.
- **KV cache INT8** por padrão (`--kv-format int8`); `--activations bf16` no M3 Max (o tile INT8
  de ativação no prefill é caminho M5+).
- Até **4 lanes de requests concorrentes** por padrão (o perfil oMLX limitava a 2).

O `oMLX 0.8.8` (21 de dezembro) adiciona máscara de janela deslizante (~2,5–4,6%) e prefill INT8 de
ativação + verify DFlash mais rápido em **M5**; não tem a divisão ANE do Muse. No M3 Max, o ganho
relevante é o Splash. O `muse-inference` (ExecuTorch da Meta) existe, mas não foi medido aqui; o
Splash 1.9.1 foi escolhido pelos números publicados em M3 Max e pelo suporte ativo ao Muse.

---

## 2. Resultado esperado

- checkpoint `oQ4e` fixado de 19,15 GiB (`a1db109`) e assistente DFlash2 INT4 empacotado da Meta de
  1,75 GB (`1966a87`);
- release Splash `1.9.1` fixado (`commit 4250b8664936`), extraído em `runtime/splash/` privado com
  SHA-256 verificado;
- contexto operacional de `262144` tokens (o checkpoint declara `1048576`), imposto por
  `--max-context` do Splash;
- DFlash2 habilitado contra o diretório local `assistant/` com `--verify-rows all` (verificação
  fixa de 8 linhas em vez de adaptativa); visão ignorada com `--language-only`;
- 4 lanes concorrentes, cache de prefixo SSD persistente de 40 GB em `state/cache/`;
- fachada texto puro via `--no-webui --language-only --offline`; rotas
  `/v1/chat/completions`, `/v1/messages` (Anthropic Messages), `/v1/responses`, `/v1/models`,
  `/status`, `/health`;
- auth Bearer/x-api-key vinda de arquivo privado (`SPLASH_API_KEY`, nunca na linha de comando);
- `HOME`, `TMPDIR`, `SPLASH_DATA_DIR`, `HF_HOME` privados em `state/`; estado só do dono;
- listener em `0.0.0.0:8088` para a LAN, com allow-lists de `Host`/CORS para o IP da LAN;
- rede de saída negada via `sandbox-exec`.

### O que não está incluído

- visão/imagem/vídeo: `--language-only`; a torre de visão do oQ4e está em disco mas não carrega;
- os 1M de contexto completos: `262144` é a janela operacional;
- parser gramatical de `Think`: o Muse Glimmer usa protocolo de canais; o Splash separa
  `reasoning_content` nativamente; `reasoning_effort` (`low`, `medium`, `high`, `xhigh`) chega ao
  template, padrão `xhigh`;
- runtime oMLX: este perfil é só Splash; o bundle oMLX é o fallback separado.

### O esforço de raciocínio pesa mais que a velocidade de decode

O ajuste da própria Meta e os benchmarks da release comunitária mostram que `low` produz quase a
mesma pontuação que `xhigh` com cerca de um quinto dos tokens de saída (Shiftedx Bench release:
124–125/134 em low contra 120 em xhigh, 11K contra 63K tokens de qualidade). Em trabalho
interativo/agente isso pesa mais no tempo de parede que tok/s bruto. Este bundle mantém o padrão do
template em `xhigh` (igual ao perfil antigo e ao roteador) e expõe `chat-fast` (`low`) para trabalho
rápido. Use `high`/`xhigh` em corridas agênticas longas.

---

## 3. Resultados medidos

Registrado em 23 de dezembro de 2026 no M3 Max de referência (GPU de 40 núcleos, 128 GB), request
único salvo indicação, alvo oQ4e + assistente INT4 empacotado da Meta, Splash 1.9.1, contexto
262144, KV INT8 padrão, ativações BF16, divisão ANE ligada. A sonda de contexto é a mesma usada na
comparação oMLX (`max_tokens=256`, thinking padrão `xhigh`, mesmos prompts, ~256 tokens de saída).

### Decode curto (128 tokens, low effort, greedy, cache salt novo)

| Tarefa | Decode tok/s no servidor | tok/s efetivo na parede |
|---|---:|---:|
| Parágrafo em prosa | 33,6–36,1 | 33,6–36,1 |
| Código Python | 59,4–66,3 | 59,4–66,3 |
| Objeto JSON | 133–149 | 133–149 |

A produção usa `--verify-rows all` — o equivalente no Splash de `dflash_verify_mode: "dflash"` do
oMLX (não-adaptativo): todas as linhas do bloco do draft são verificadas, o greedy repete em
servidor isolado. Com o padrão anterior `--verify-rows auto`, os mesmos prompts mediam 29–37 prosa,
~42,6 código e ~132 JSON; a verificação fixa elevou código ~40–55% e JSON ~5–15%, prosa igual.
Aceitação DFlash: 3,9–7,6 tokens/ciclo. Um probe de 30k depois da troca mediu 87,4 s de prefill
(345 tok/s sem cache), 43,9 tok/s de decode e 93,2 s de parede; a rodada auto anterior em 30k foi
80,3 s / 374 tok/s / 46,3 / 85,8 s — verify rows só muda a verificação do decode, então a diferença
de prefill é variância de rodada/calibração (cache de calibração ANE vs calibração nova).
Prosa curta não é mais rápida que o número antigo do servidor oMLX (38,8 tok/s greedy); saída
estruturada é bem mais rápida. Os ganhos maiores estão no prefill e em contexto longo.

### Contexto longo, Splash vs oMLX 0.8.7 no mesmo checkpoint

| Alvo do prompt | Motor | Prompt tok | KV reaproveitado | Prefill s | Prefill tok/s | Decode tok/s | Parede s | Agulha |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 30k | Splash 1.9.1 | 30.133 | 128 | 80,3 | 373,8 | 46,3 | 85,8 | raciocínio |
| 30k | oMLX 0.8.7 | 30.133 | 128 | 189,9 | 158,7 | 15,3 | 204,8 | raciocínio |
| 120k | Splash 1.9.1 | 120.136 | 14.976 | 558,7 | 188,2 | 33,8 | 566,3 | raciocínio |
| 120k | oMLX 0.8.7 | 120.136 | 14.336 | 812,2 | 130,3 | 15,9 | 828,4 | raciocínio |
| 260k | Splash 1.9.1 | 260.147 | 44.992 | 1.586,9 | 135,7 | 19,9 | 1.599,9 | raciocínio |
| 260k | oMLX 0.8.7 | 260.147 | 59.392 | 2.122,1 | 94,6 | 13,5 | 2.141,3 | conteúdo+raciocínio |

Legenda: **Prompt tok** — `usage.prompt_tokens`, inclui tokens reaproveitados; **KV reaproveitado**
— KV casado do cache de prefixo (`reuse_end_tokens` no Splash, `cached_tokens` no oMLX); **Prefill
s** — tempo até o primeiro token menos decode (`own prefill` no Splash; timer de prefill no oMLX);
**Prefill tok/s** — `(prompt - KV reaproveitado) / prefill s`; **Decode tok/s** — decode
servidor/efetivo sobre a resposta (256 tokens, primeiro delta excluído); **Parede s** — relógio do
cliente para o request completo; **Agulha** — onde a agulha apareceu (bloco de raciocínio ou
conteúdo visível).

O Splash é **2,36× mais rápido até o primeiro token em 30k**, **1,45× em 120k** e **1,34× em 260k**;
o decode é **3,0× / 2,1× / 1,5×** mais rápido nesses tamanhos. O ganho diminui em contexto muito
longo porque a computação densa de 30B mais as 13 camadas de atenção global está perto do roofline
do M3 Max; o framework só tira overhead, não cria FLOPs. Em 30k a divisão ANE elimina o gargalo do
FFN e os kernels de janela deslizante do Splash evitam máscaras completas.

### Três requests concorrentes (~24k tokens cada, frios)

| Motor | TTFT 1 / 2 / 3 | Todos terminam | Estimativa frio único | Fator |
|---|---:|---:|---:|---:|
| Splash 1.9.1 (4 lanes) | 69,9 / 153,9 / 248,0 s | 249,3 s | ~70 s | 3,6× |
| oMLX 0.8.7 (2 lanes) | 297,3 / 297,3 / 459,4 s | 462,8 s | ~156 s | 3,0× |

tokens de prompt: Splash 23.688 cada, oMLX 24.752 cada (mesmo padding de template; nonces
diferentes, prefixos distintos). O scheduler do Splash ainda roda um prefill por vez para vazão,
então os requests enfileiram em passos de ~80 s; o decode se sobrepõe aos prefills seguintes. O
tempo total de parede é **1,86× mais rápido** nesse tamanho. Projeção dos três em 120k: Splash
~3 × 9,3 min ≈ 28 min contra oMLX ~46 min; em 260k: Splash ~3 × 26,5 min ≈ 79 min contra oMLX
~2 h 18 min. As projeções assumem a mesma serialização de prefill; a sobreposição de decode reduz
um pouco a cauda.

### Comparação entre modelos (atualizada com Splash)

| Contexto | Modelo (motor) | Prompt tok | Prefill tok/s | Decode tok/s | Parede s |
|---:|---|---:|---:|---:|---:|
| 30k | Qwen4-35B-A3B oMLX (MTP off) | 30.015 | 1.373,8 | 81,2 | 23,3 |
| 30k | Nemotron Cascade 3 oMLX (MTP-3) | 30.003 | 934,1 | 69,1 | 35,9 |
| 30k | Muse Glimmer 1.5 (Splash) | 30.133 | 373,8 | 46,3 | 85,8 |
| 30k | *Muse Glimmer 1.5 (oMLX, antigo)* | 30.133 | 158,7 | 15,3 | 204,8 |
| 120k | Qwen4-35B-A3B oMLX | 120.015 | 1.256,2 | 71,8 | 87,4 |
| 120k | Nemotron Cascade 3 oMLX | 120.006 | 554,6 | 44,1 | 196,4 |
| 120k | Muse Glimmer 1.5 (Splash) | 120.136 | 188,2 | 33,8 | 566,3 |
| 120k | *Muse Glimmer 1.5 (oMLX, antigo)* | 120.136 | 130,3 | 15,9 | 828,4 |
| 260k | Qwen4-35B-A3B oMLX | 260.019 | 938,4 | 44,7 | 218,9 |
| 260k | Nemotron Cascade 3 oMLX | 259.998 | 303,8 | 32,7 | 665,9 |
| 260k | Muse Glimmer 1.5 (Splash) | 260.147 | 135,7 | 19,9 | 1.599,9 |
| 260k | *Muse Glimmer 1.5 (oMLX, antigo)* | 260.147 | 94,6 | 13,5 | 2.141,3 |

Qwen4 e Nemotron são MoE com ~3B parâmetros ativos; o Muse Glimmer é denso de 29,6B, então lê
todos os pesos por token e não alcança o decode MoE. O Splash muda a posição do Muse em contexto
curto de 9× mais lento que o Qwen4 para 3,7× no prefill e 5,4× no tempo de parede; a arquitetura
densa continua sendo o limite em 260k.

**Ressalva de quantização:** os três checkpoints pertencem à família `oQ4e` (base 4 bits affine
grupo 64 com tensores elevados a mais bits), mas não estão em precisão efetiva idêntica: Qwen4
4,96 bits/peso (753 tensores elevados em 4/32, 6/64, 8/64, 8/128), Nemotron Cascade 3 ~5,13
bits/peso (118 tensores elevados para 8/64, build comunitário calibrado por imatrix), Muse Glimmer
5,52 bits/peso (103 tensores elevados: 98 em 5/64, 5 em 6/64, build comunitário `mlx-community`,
mais uma torre de visão BF16 não carregada e um draft DFlash2 INT4 separado). A diferença de
vazão é dominada por denso versus parâmetros ativos MoE, não pela diferença de bits.

### Memória e partida

| Medição | Resultado |
|---|---|
| Memória real do Splash carregado | 19,9 GB (pico 20,1 GB) |
| Orçamento do guard | teto Metal automático de 113,1 GB; reserva do host respeitada |
| Partida fria | carga ~4 s + warmup/calibração ~62 s + 18 passos ≈ 80–90 s |
| Partida com calibração em cache | ~20–30 s |
| Divisão ANE | share 0,51 (512+ linhas) / 0,62 em dois passos (1024+); 36,9 vs 63,2 ms por camada FFN de 1024 linhas na calibração |
| Roteamento | `/v1/models` anuncia o alias `muse-glimmer-15-30b` e `local/muse-glimmer-15-30b`; `max_model_len 262144` |

---

## 4. Capacidade e disco

O perfil precisa de ~21 GiB de modelo + 1,7 GiB de assistente + 0,5 GiB de runtime Splash + até
40 GB de cache SSD. Gate do instalador: 75 GiB livres. Estado é só do dono: `state/api-key`,
`state/auth-header`, `state/data` (`thinking.key` do Splash e links do modelo preparado),
`state/cache` (cache persistente de prefixo), `state/home`, `state/tmp`, `state/hf`, `state/logs`.

---

## 5. Pré-requisitos

Use o usuário normal que vai rodar Metal/ANE, nunca `sudo`.

```bash
sw_vers
system_profiler SPHardwareDataType SPDisplaysDataType | head -20
df -h "$HOME"
lsof -nP -iTCP:8088 -sTCP:LISTEN    # precisa estar vazio
```

O Splash 1.9.1 exige macOS 26.4 ou mais novo em Apple silicon e mínimo de 32 GB de RAM (o caso
medido tem 128 GB). O instalador recusa macOS antigo, não-arm64, pouca memória, porta ocupada,
LaunchAgent carregado ou menos de 75 GiB livres.

---

## 6. Instalação

```bash
cd examples/muse-glimmer-15-30b-splash
./install.sh                                     # alvo padrão: ~/models/muse-glimmer-15-30b-splash
./install.sh --target /Volumes/fast/models/muse-glimmer-15-30b-splash
./install.sh --skip-download                     # model/ e assistant/ já preenchidos
```

O instalador verifica a plataforma, baixa e valida o SHA-256 do archive fixado do Splash, extrai em
`runtime/splash/`, baixa o checkpoint fixado e o assistente INT4 da Meta pelo Python embutido, gera
estado só do dono, cria o link `~/bin/muse-glimmer-15-30b` e roda o verificador criptográfico
completo.

Migrando do perfil oMLX na mesma máquina, evite um segundo download de 19 GiB: clone
`~/models/muse-glimmer-15-30b/model` com `cp -cR` (clone APFS; não ocupa blocos extras) para o
`model/` do novo alvo, copie os quatro arquivos fixados do assistente para `assistant/` e rode
`./install.sh --target ... --skip-download`. Copie `state/api-key` e regenere `state/auth-header`
depois da instalação para preservar as chaves dos clientes existentes. O perfil antigo fica
intacto para rollback.

Saída esperada no final:

```text
experiment valid (full cryptographic); model=a1db109; assistant=1966a87; splash=1.9.1; outbound=denied
```

---

## 7. Verificação

```bash
PROFILE="$HOME/models/muse-glimmer-15-30b-splash"
"$PROFILE/muse-glimmer-15-30b" verify            # criptográfica completa (~20 GB lidos)
"$PROFILE/muse-glimmer-15-30b" verify --quick    # estrutural, usada em cada partida
```

`--quick` confere metadados/hashes do release Splash (só tamanho/metadados), conjunto exato de
arquivos do modelo, identidades do assistente, estado privado, sandbox, contrato de partida e
ligação do Open WebUI. O modo completo re-hasheia os cinco shards, metadados do modelo (git blob
SHA-1 para não-LFS), arquivos do assistente e binários do motor Splash.

---

## 8. Primeira partida e smoke

```bash
muse-glimmer-15-30b start
muse-glimmer-15-30b status
muse-glimmer-15-30b chat-fast "Responda somente com a palavra OK."
```

`status` mostra o modelo carregado, requests ativos/enfileirados, memória real/guard, taxa de
prefill, estado da divisão ANE e estado térmico/de memória. Confirme bind e identidade:

```bash
PROFILE="$HOME/models/muse-glimmer-15-30b-splash"
lsof -nP -iTCP:8088 -sTCP:LISTEN
curl --fail --silent --show-error -H "@$PROFILE/state/auth-header" \
  http://127.0.0.1:8088/v1/models | python3 -m json.tool
```

Exija listener `*:8088`, primeiro ID `muse-glimmer-15-30b` com `max_model_len: 262144`, ID
carregado `local/muse-glimmer-15-30b`, `reasoning.efforts = low/medium/high/xhigh`.

A autenticação falha fechada:

```bash
curl --silent --output /dev/null --write-out '%{http_code}\n' \
  -H 'Content-Type: application/json' http://127.0.0.1:8088/v1/chat/completions \
  --data '{"model":"muse-glimmer-15-30b","messages":[{"role":"user","content":"teste"}],"max_tokens":1}'
# esperado 401
```

### Acesso de outra máquina

O listener abre todas as interfaces na LAN confiável. De outro host:

```bash
KEY="$(cat ~/models/muse-glimmer-15-30b-splash/state/api-key)"
curl -H "Authorization: Bearer $KEY" http://192.168.2.148:8088/v1/models
```

HTTP puro; a chave Bearer trafega em claro na LAN. Não há TLS nem rate limit; a concorrência é de
4 lanes. Em redes não confiáveis, use loopback com túnel SSH: mude `HOST="127.0.0.1"` em `serve.sh`,
remova os `--allowed-host`/`--allowed-origin` da LAN, ajuste os literais do verificador e reinicie.

### Evidência de DFlash e ANE

```bash
tail -30 "$HOME/models/muse-glimmer-15-30b-splash/state/launcher.log"
```

A partida deve mostrar `Neural Engine FFN split at share ...`, `DFlash drafter loaded ...
kind=dflash2`, `Runtime precision ... KV cache int8 ... activations bf16; the Neural Engine FFN
split multiplies its share in int8` e `Ready ... context 256K ...`. As linhas de request mostram
`tok/cycle` (aceitação do DFlash).

### Canário de contexto longo

```bash
"$PROFILE/runtime/splash/python/bin/python3" -s "$PROFILE/context-canary.py"
```

Envia prompts de 5k/30k/60k palavras com agulha, aceita recuperação em `content` ou
`reasoning_content`, e grava `context-canary-results.json`. Não rode com outro request em voo.

---

## 9. Operação diária

```bash
muse-glimmer-15-30b start | stop | restart | status | logs | launcher-logs
muse-glimmer-15-30b chat "prompt"           # reasoning_effort xhigh (padrão)
muse-glimmer-15-30b chat-medium "prompt"    # reasoning_effort medium
muse-glimmer-15-30b chat-fast "prompt"      # reasoning_effort low
```

Amostragem do launcher: `temperature 1.0`, `top_p 0.95`, `top_k 64`, igual ao model card. O Splash
devolve o raciocínio do protocolo `<think>` como `reasoning_content` e o texto visível como
`content`; clientes Anthropic Messages recebem blocos `thinking` mais `text`/`tool_use` (o roteador
`18787` traduz).

Para trabalho agêntico longo, recomenda-se `xhigh`/`high`; para perguntas rápidas, `chat-fast` usa
`low`, que gasta cerca de cinco vezes menos tokens de saída com pontuação quase igual.

---

## 10. Open WebUI e OpenCode

```text
URL:       http://127.0.0.1:8088/v1
API Key:   conteúdo de ~/models/muse-glimmer-15-30b-splash/state/api-key
Model ID:  muse-glimmer-15-30b
```

`wire-open-webui.py` (rodar com o Open WebUI parado) adiciona ou atualiza a conexão, a linha do
modelo (`muse-glimmer.muse-glimmer-15-30b`, exibição `Muse Glimmer 1.5 30B oQ4e (Splash)`), a chave
e o grant curinga. Clientes existentes que já têm a chave antiga continuam funcionando se a chave
foi preservada na migração.

Compactação (mesma margem de 16384 tokens):

```dotenv
ENABLE_CONTEXT_COMPACTION=true
CONTEXT_COMPACTION_MODEL='muse-glimmer.muse-glimmer-15-30b'
CONTEXT_COMPACTION_TOKEN_THRESHOLD=245760
CONTEXT_COMPACTION_TOKEN_CAP=245760
CONTEXT_COMPACTION_RETENTION_PERCENTAGE=40
```

OpenCode: provider com `"apiKey": "{file:~/models/muse-glimmer-15-30b-splash/state/api-key}"`,
`"context": 262144`, `"output": 8192`, `"reserved": 16384`.

---

## 11. Autostart

```bash
muse-glimmer-15-30b stop
PROFILE="$HOME/models/muse-glimmer-15-30b-splash"
PLIST="$HOME/Library/LaunchAgents/com.local.muse-glimmer-15-30b-splash.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed "s#__PROFILE_ROOT__#$PROFILE#" \
  "$PROFILE/com.local.muse-glimmer-15-30b-splash.plist.template" > "$PLIST"
plutil -lint "$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
```

Sem `KeepAlive`: um crash não reinicia o modelo pesado. Remova com `launchctl bootout` e apagando o
plist. O perfil oMLX antigo usa outro label (`com.local.muse-glimmer-15-30b`), então os dois podem
ficar carregados, mas só um pode usar a porta `8088`.

---

## 12. Rollback para 32K / oMLX

- **32K**: pare e troque `--max-context 262144` por `--max-context 32768` em `serve.sh`, ajuste o
  literal do verificador e os clientes (`context: 32768`, `reserved: 8192`; WebUI
  threshold/cap 24000); reinicie. Para voltar, restaure `262144`.
- **Fallback oMLX**: pare este perfil, inicie o antigo
  `~/models/muse-glimmer-15-30b/muse-glimmer-15-30b start` (mesma porta, mesmo alias, mesma chave se
  preservada); aponte o caminho da chave no roteador de volta se diferente. Os artefatos do perfil
  antigo não foram tocados.

---

## 13. Atualização e remoção

O bundle é um perfil congelado: para atualizar Splash ou o checkpoint, instale em outro alvo,
verifique, faça smoke e promova. Guarde `state/api-key`, `state/auth-header`, `MODEL_REVISION`,
`ASSISTANT_REVISION`, `SOURCE_MANIFEST.sha256`; pesos, runtime e cache são reconstruíveis.

Remoção: pare ou faça `launchctl bootout` do agente, remova o symlink `~/bin/muse-glimmer-15-30b`,
apague as conexões dos clientes e remova o diretório do perfil.

---

## 14. Checklist de aceite

- [ ] verificador completo e quick passam;
- [ ] listener é `*:8088`, IP da LAN responde 200, request sem auth retorna 401;
- [ ] `/v1/models` lista `muse-glimmer-15-30b` com `max_model_len: 262144` e quatro efforts;
- [ ] smoke devolve `content`/`reasoning_content` separados; ciclos DFlash (`tok/cycle`) e divisão
      ANE aparecem em `launcher.log`;
- [ ] tool call devolve `get_weather` com `city: Recife` direto e pelo roteador `18787`;
- [ ] `chat-fast`, `chat-medium` e `chat` mapeiam para `low`, `medium`, `xhigh`;
- [ ] números 30k/120k/260k reproduzidos ou melhores (use cache salt novo para prefill puro);
- [ ] linha do WebUI atualizada; caminho da chave no roteador aponta para o perfil Splash.

---

## 15. Referências

- Base oficial: <https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B>
- Checkpoint fixado: <https://huggingface.co/mlx-community/Muse-Glimmer-1.5-30B-oQ4e/tree/a1db109ecb5c61a0d95db69aa093311d5c7a0165>
- Assistente INT4 fixado da Meta: <https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-INT4-assistant/tree/1966a87abdb368b106ae19d1382667ecf6d0b928>
- Splash `1.9.1`: <https://github.com/incoai/splash/releases/tag/1.9.1>
- Docs do Splash: <https://github.com/incoai/splash/tree/main/docs>
- Comparação comunitária DFlash2/motores (M4 Max): <https://huggingface.co/Shiftedx/Muse-Glimmer-1.5-30B-QAD-INT4-Vision-MLX>
- Perfil oMLX antigo: [examples/muse-glimmer-15-30b-omlx/](../muse-glimmer-15-30b-omlx/README.md)
