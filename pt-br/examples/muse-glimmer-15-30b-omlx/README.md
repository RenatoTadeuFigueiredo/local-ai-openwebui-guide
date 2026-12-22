# Muse-Glimmer-1.5-30B no M3 Max — perfil oMLX isolado

> [English](../../../examples/muse-glimmer-15-30b-omlx/README.md) · **Português**

> **Substituído em desempenho pelo [perfil Splash](../muse-glimmer-15-30b-splash/README.md).**
> O Splash 1.9.1 com o assistente DFlash2 INT4 da Meta roda o mesmo checkpoint 2,36× mais rápido no
> prefill em 30k (373,8 vs 158,7 tok/s), 3,0× mais rápido no decode em 30k e 1,86× mais rápido em
> três requests concorrentes. Este bundle oMLX fica como baseline e fallback; rode apenas um perfil
> na porta 8088.

**Data de referência:** 21 de dezembro de 2026
**Hardware medido:** MacBook Pro com Apple M3 Max, GPU de 40 núcleos e 128 GB de memória unificada
**Sistema/runtime:** macOS 15 ou superior, Python 3.12, oMLX `0.8.7`
**Modelo local:** `muse-glimmer-15-30b`
**API:** `http://127.0.0.1:8088/v1`

Este bundle instala o `Muse-Glimmer-1.5-30B` — modelo causal denso de 29,6B parâmetros com encoder
de percepção de 1,8B, 39 camadas de atenção local (janela 2048) e 13 globais, contexto de 1M tokens e
entrada de texto/imagem/vídeo — em diretório, porta e verificador próprios. Nada nos perfis
existentes muda, incluindo o `qwen4-35b-omlx` na porta 8087.

```text
mlx-community/Muse-Glimmer-1.5-30B-oQ4e
@ a1db109ecb5c61a0d95db69aa093311d5c7a0165
```

O checkpoint do `mlx-community` é uma quantização `oQ` da comunidade que declara
`meta-models/Muse-Glimmer-1.5-30B` como base. Apenas a revisão escolhida e seus arquivos são
autenticados aqui; a equivalência tensor a tensor com o BF16 oficial não é provada.

Um draft DFlash-2 fixado é instalado junto:

```text
kaisers/Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit
@ 5cff2e6493d8983b9d8510efc8163f3bd4696238
```

Esse draft é uma conversão independente da comunidade do assistant BF16 da Meta; não é publicado
pela Meta nem pelo autor do checkpoint alvo.

---

## 1. Checkpoint e runtime

O alvo é um build `oQ4e` de precisão mista: base afim 4 bits grupo 64 com 103 overrides elevados
(98 tensores em 5 bits e 5 em 6 bits), 2272 tensores indexados em 5 shards, 5,52 bits/peso efetivos.
O modelo de linguagem ocupa 15,6 GiB e a torre de visão continua BF16 com 3,6 GiB, total de 19,15 GiB.

O runtime é oMLX `0.8.7` (lançado em 18 de dezembro de 2026), a versão que quantizou o checkpoint e
traz o patch de compatibilidade `muse_glimmer`, o parser de saída do protocolo de canais e o caminho
de block drafter DFlash-2. O perfil Qwen4 anterior permanece no `0.8.6rc1`.

| Bundle | Payload | Bits/peso efetivos |
|---|---:|---:|
| `mlx-community/Muse-Glimmer-1.5-30B-oQ4e` (usado aqui) | 19,15 GiB | 5,52 |
| `mlx-community/Muse-Glimmer-1.5-30B-MLX-4bit` | 18,18 GiB | 4,00 |
| `meta-models/Muse-Glimmer-1.5-30B` (BF16) | 59,6 GB | 16,0 |

Oito bits não são usados aqui: o modelo denso de 30B lê todos os pesos a cada token, então dobrar os
bits de peso corta o decode quase pela metade. O build `oQ4e` mantém elevações para 5/6 bits apenas
nas projeções sensíveis.

---

## 2. Resultado esperado

- checkpoint `oQ4e` fixado de 19,15 GiB (`a1db109`) e draft DFlash-2 4 bits fixado de 1,71 GB (`5cff2e6`);
- venv Python 3.12 isolado com oMLX `0.8.7` e seu snapshot exato de dependências;
- contexto operacional de `262144` tokens (o checkpoint declara `1048576`), saída limitada a `8192`,
  `prompt + output <= context` imposto pela fachada;
- DFlash-2 habilitado contra o diretório local do draft (`dflash_block_size: 8`, adaptativo,
  re-quantização do draft desligada porque o arquivo já é 4 bits);
- concorrência de até duas requisições com chunked prefill, cache SSD de prefixo de 40 GB, `HOME`
  privado e estado relativo ao `HOME`;
- seis rotas de inferência/estado atrás de Bearer, sem rotas de admin/MCP/download;
- listener em `0.0.0.0:8088` para uso da API por outras máquinas da LAN;
- rede de saída negada por `sandbox-exec`.

### O que não está incluído

- visão. O checkpoint carrega o encoder de percepção, mas a fachada serve apenas texto;
- YaRN / 1M. `262144` é a janela operacional;
- parser de raciocínio por gramática. O Muse Glimmer usa o protocolo de canais (`to=self` /
  `to=user`); `reasoning_parser` é nulo e `reasoning_effort` (`low`, `medium`, `high`, `xhigh`) passa
  pelo template de chat;
- benchmarks de qualidade, estabilidade de longa duração, comportamento térmico.

### DFlash e o guard de posição de MTP

O guard de posição do bundle Qwen4 é anterior aos block drafters. Um estado DFlash mantém
`mtp_cache` vazio, e seu bloco de verify pode ser maior que a saída restante porque o engine corta os
tokens emitidos em `max_tokens`. O guard neste bundle, portanto:

- pula as checagens de posição do cache de cabeça quando `state.mtp_cache` é lista vazia (block drafter);
- pula a rejeição `draft_count + 1 > remaining_output` para esse estado, mantendo as checagens de
  posição do alvo e de contexto e a checagem de `max_tokens` (`remaining_output > 0`);
- mantém o comportamento estrito de MTP e todos os testes do guard para caches de cabeça não vazios.

O bundle Qwen4 não foi alterado.

---

## 3. Resultados medidos

Registrados em 21 de dezembro de 2026 no hardware de referência com o `qwen4-35b-omlx` também
carregado na porta 8087. São medições únicas de uma máquina, não uma campanha de benchmark.

| Medição | Resultado |
|---|---|
| Carga do modelo | 20,10 GB informado pela descoberta (16,48 GB só texto), processo residente de 20,5 GiB |
| Smoke (`Diga OK`, 32 tokens, temp 0) | devolve conteúdo; `reasoning_content` separado |
| Sanidade de raciocínio (capital do Brasil, effort low) | `A capital do Brasil é Brasília.` |
| Aceitação DFlash, 128 tokens greedy | 85–96% aceitos, 4,0–4,3 tokens/ciclo, `kind=dflash2` |
| Decode, 128 tokens greedy, 1 requisição, DFlash | 38,8 tok/s no servidor; 29,5 tok/s efetivos de parede |
| Decode, 128 tokens greedy, 1 requisição, sem DFlash | 20,9 tok/s no servidor; 17,8 tok/s efetivos de parede |
| Decode, 2 simultâneas, DFlash | 19,9 tok/s por requisição no servidor; 30,1 tok/s agregados efetivos |
| Decode, 3 simultâneas, DFlash | 16,6 tok/s por requisição no servidor; 29,3 tok/s agregados efetivos |
| Decode, 5 simultâneas, DFlash | 15,6 tok/s por requisição no servidor; 22,9 tok/s agregados efetivos |
| TTFT morno, prompt de 155 tokens com cache hit | 0,17 s |
| Prefill frio, prompt de 155 tokens | 1,3 s (~120 tok/s) |
| Memória com o Qwen4 também residente | 22,1 GB de 29,1 GB de limite dinâmico do guard |

O limite do guard oscilou enquanto os dois modelos estavam carregados (27–30 GB); com o modelo
sozinho, espera-se o limite maior visto no Qwen4. `generation_tokens_per_second` varia com o prompt e
a temperatura porque a aceitação do DFlash varia; prosa com amostragem a temperatura 0,7 mediu
21 tok/s numa resposta de 68 tokens.

### Comparação com o Qwen4-35B-A3B nesta mesma máquina

O Qwen4 é um MoE de 35B com 3B parâmetros ativos, então lê muito menos pesos por token; o Muse
Glimmer é denso e lê ~16–19 GB por token. Por isso o Qwen4 decodifica cerca de 2,5–3x mais rápido.

| Medição | Muse Glimmer 1.5 DFlash | Qwen4-35B-A3B |
|---|---:|---:|
| 1 requisição, decode no servidor | 38,8 tok/s | 111,3 tok/s (MTP ligado) / 98,2 (MTP desligado) |
| 2 simultâneas, por requisição | 19,9 tok/s | 65,3 tok/s (MTP desligado) |
| 5 simultâneas, por requisição | 15,6 tok/s | 38,3 tok/s (MTP desligado) |
| Payload | 19,15 GiB + 1,7 GB de draft | 32,8 GiB |
| KV em 262144 | ~3,5 GB (13 camadas globais, 2 cabeças KV) | tabela n-gram de 20B domina |

Os benchmarks divulgados pela Meta no model card (autorrelatados, não reproduzidos aqui) favorecem o
Muse Glimmer em código agêntico e raciocínio, enquanto o Qwen4 lidera em conhecimento factual:

| Benchmark | Muse Glimmer 1.5 | Qwen4-35B-A3B |
|---|---:|---:|
| AA Intelligence Index | 34 | 25 |
| DeepSWE v1.1 | 74,1 | 63,0 |
| Terminal-Bench 4.1 | 34,9 | 21,2 |
| Agent's Last Exam | 39,7 | 28,9 |
| Tokens de saída por tarefa (AA) | 66,2K | 205,1K |
| AA-Omniscience | -5,9 | 2,0 |

Menos tokens de saída por tarefa pode compensar parte do decode mais lento em tempo de parede.

Não medido: canários de contexto longo, chamadas de ferramenta, visão, avaliações de qualidade,
comparação com os perfis de 27B ou 9B.

---

## 4. Capacidade e disco

O memory guard `safe` rejeita antes de o sistema fazer swap. Os pesos de linguagem são 15,6 GiB, o
draft 1,6 GiB e a torre de visão BF16 3,6 GiB; em `262144` tokens o cache KV fica em cerca de 3,5 GB
porque só 13 das 52 camadas são globais e o GQA tem 2 cabeças KV.

O instalador exige **75 GiB livres**: checkpoint ~21 GiB, draft ~1,7 GiB, runtime ~1,5 GiB, cache de
até 40 GB e margem operacional.

---

## 5. Pré-requisitos

Use o usuário normal que executará MLX/Metal. Não use `sudo`.

```bash
sw_vers
system_profiler SPHardwareDataType SPDisplaysDataType | head -20
df -h "$HOME"
lsof -nP -iTCP:8088 -sTCP:LISTEN    # deve estar vazio
brew install python@3.12            # se python3.12 não existir
```

O instalador refaz o gate (Apple Silicon, 32 GB ou mais, macOS 15+, `python3.12`, porta livre,
LaunchAgent descarregado, disco livre) e falha fechado.

---

## 6. Instalação

```bash
cd examples/muse-glimmer-15-30b-omlx
./install.sh                                     # alvo padrão: ~/models/muse-glimmer-15-30b
./install.sh --target /Volumes/fast/models/muse-glimmer-15-30b
./install.sh --skip-download                     # restauro sobre model/ e dflash-draft/ existentes
```

O script baixa o wheel fixado, verifica o SHA-256, monta o venv a partir de
`requirements-runtime.txt`, instala o wheel com `--no-deps`, baixa o checkpoint e o draft fixados,
gera os arquivos de estado só do dono, cria o alias do modelo e roda o verificador completo.

Final esperado:

```text
Install validated.
Profile: .../models/muse-glimmer-15-30b
Model:   muse-glimmer-15-30b
API:     http://127.0.0.1:8088/v1
```

A verificação completa relê e faz hash de ~21 GB; espere cerca de meio minuto na máquina de referência.

---

## 7. Verificação

```bash
PROFILE="$HOME/models/muse-glimmer-15-30b"
"$PROFILE/muse-glimmer-15-30b" verify            # criptográfica completa
"$PROFILE/muse-glimmer-15-30b" verify --quick    # estrutural, usada a cada start
"$PROFILE/runtime/venv/bin/python" -m pip check
```

`--quick` confere versões, estrutura, tamanhos, configuração, isolamento, rotas, presença do draft e
regressões dos guards sem reler os shards.

---

## 8. Primeiro start e smoke

```bash
muse-glimmer-15-30b start
muse-glimmer-15-30b status
muse-glimmer-15-30b chat-fast "Responda somente com a palavra OK."
```

Confirme o bind e o modelo anunciado:

```bash
PROFILE="$HOME/models/muse-glimmer-15-30b"
lsof -nP -iTCP:8088 -sTCP:LISTEN
curl --fail --silent --show-error -H @"$PROFILE/state/auth-header" \
  http://127.0.0.1:8088/v1/models | python3 -m json.tool
```

Exija listener em `*:8088`, Model ID `muse-glimmer-15-30b`, `max_model_len: 262144` e
`max_tokens: 8192`.

A autenticação deve falhar fechada:

```bash
curl --silent --output /dev/null --write-out '%{http_code}\n' \
  -H 'Content-Type: application/json' http://127.0.0.1:8088/v1/chat/completions \
  --data '{"model":"muse-glimmer-15-30b","messages":[{"role":"user","content":"teste"}],"max_tokens":1}'
```

Esperado `401` ou `403`.

### Acesso de outra máquina

O perfil escuta em todas as interfaces porque a máquina está numa LAN confiável. Do outro host:

```bash
KEY='<conteúdo do arquivo api-key>'
curl -H "Authorization: Bearer $KEY" http://192.168.2.148:8088/v1/models
```

O firewall de aplicativos do macOS já permite conexões de entrada para o interpretador fixado
(`/usr/libexec/ApplicationFirewall/socketfilterfw --getappblocked <python>`); se um dia bloquear,
`sudo /usr/libexec/ApplicationFirewall/socketfilterfw --add <python>` reabre.

**Exposição:** o transporte é HTTP puro. A chave Bearer viaja em texto claro na LAN, então quem
farejar o segmento e tiver a chave ganha acesso total à inferência. Não há TLS, rate limit, e a
concorrência é dois. Para redes não confiáveis, mantenha em loopback e use túnel SSH — troque
`BIND_HOST = "127.0.0.1"` em `secure_server.py`, `"host": "127.0.0.1"` em `state/settings.json` e as
expectativas do verificador, e reinicie.

### Sub chaves por convidado

O oMLX aceita chaves Bearer extras em `auth.sub_keys` no `state/settings.json`, além da chave
principal em `state/api-key`. Nenhuma rota extra é exposta, então adicione ou remova editando o
arquivo e reiniciando. Mantenha o modo `600`; as chaves ficam em texto claro ali.

```bash
muse-glimmer-15-30b stop
python3 -I - <<'PY'
import json, secrets, datetime, pathlib
p = pathlib.Path.home() / "models/muse-glimmer-15-30b/state/settings.json"
d = json.load(open(p))
k = "sk-muse-" + secrets.token_hex(24)
d["auth"].setdefault("sub_keys", []).append(
    {"key": k, "name": "guest", "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
)
json.dump(d, open(p, "w"), indent=2)
print(k)
PY
muse-glimmer-15-30b start
```

A chave principal continua funcionando; chave errada ou ausente devolve `401`. Para revogar um
convidado, remova a entrada de `auth.sub_keys` e reinicie.

### Evidência do DFlash

```bash
grep -E 'DFlash|dflash|MTP\[' "$PROFILE/state/logs/server.log" | tail -20
```

Exija `DFlash enabled ... as a batched drafter`, `DFlash drafter loaded ... kind=dflash2` e resumos
`MTP[...]` por requisição com contagens `accept=...`. O log rotula ciclos de DFlash como `MTP`
porque os dois caminhos compartilham o mesmo batch generator.

### Canário de contexto longo

```bash
"$PROFILE/runtime/venv/bin/python" "$PROFILE/context-canary.py"
```

Envia prompts de 5k/30k/60k palavras (18k/109k/218k tokens) com uma agulha e grava
`context-canary-results.json`. Rode sem outra requisição em voo.

---

## 9. Operação diária

```bash
muse-glimmer-15-30b start | stop | restart | status | logs | launcher-logs
muse-glimmer-15-30b chat "prompt"           # reasoning_effort xhigh
muse-glimmer-15-30b chat-medium "prompt"    # reasoning_effort medium
muse-glimmer-15-30b chat-fast "prompt"      # reasoning_effort low
```

O launcher envia amostragem `temperature 1.0`, `top_p 0.95`, `top_k 64`, conforme o model card.

---

## 10. Open WebUI e OpenCode

Ambos consomem o mesmo endpoint de loopback. Injeção da chave a partir do arquivo:

```text
URL:       http://127.0.0.1:8088/v1
API Key:   conteúdo de ~/models/muse-glimmer-15-30b/state/api-key
Model ID:  muse-glimmer-15-30b
```

Open WebUI, na mesma máquina: `Admin Settings → Connections → OpenAI`, prefixo `muse-glimmer`,
filtro `muse-glimmer-15-30b`, ID resultante `muse-glimmer.muse-glimmer-15-30b`. No Docker, use
`host.docker.internal` em vez de `127.0.0.1`.

`wire-open-webui.py` faz o mesmo sem interação: adiciona a conexão
(`http://127.0.0.1:8088/v1`, prefixo `muse-glimmer`), uma linha de modelo visível e uma grant de
leitura com curinga. Rode com o serviço WebUI parado.

Compactação, usando a mesma margem de 16384 tokens dos outros perfis:

```dotenv
ENABLE_CONTEXT_COMPACTION=true
CONTEXT_COMPACTION_MODEL='muse-glimmer.muse-glimmer-15-30b'
CONTEXT_COMPACTION_TOKEN_THRESHOLD=245760
CONTEXT_COMPACTION_TOKEN_CAP=245760
CONTEXT_COMPACTION_RETENTION_PERCENTAGE=40
```

OpenCode: bloco de provider com `"apiKey": "{file:~/models/muse-glimmer-15-30b/state/api-key}"`,
`"context": 262144`, `"output": 8192` e `"reserved": 16384`.

---

## 11. Autostart

```bash
muse-glimmer-15-30b stop
PROFILE="$HOME/models/muse-glimmer-15-30b"
PLIST="$HOME/Library/LaunchAgents/com.local.muse-glimmer-15-30b.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed "s#__PROFILE_ROOT__#$PROFILE#" \
  "$PROFILE/com.local.muse-glimmer-15-30b.plist.template" > "$PLIST"
plutil -lint "$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
```

Sem `KeepAlive`: um crash não reinicia o modelo pesado. Remova com `launchctl bootout` e `rm`, que
não tocam nos pesos.

---

## 12. Rollback para 32K

Pare, ajuste `sampling.max_context_window`, `sampling.max_context_window_policy` e o
`max_context_window` por modelo para `32768` em `state/settings.json` e `state/model_settings.json`,
rode `verify --quick` e inicie. Ajuste os clientes (`context: 32768`, `reserved: 8192`; WebUI
threshold/cap `24000`) antes de reabrir o uso. Para voltar, é preciso `262144` nos três campos e os
valores dos clientes restaurados.

---

## 13. Atualização e remoção

O bundle é um perfil congelado: para atualizar, instale em outro diretório, verifique, faça smoke e
promova. Preserve `state/settings.json`, `state/model_settings.json`, `state/api-key`,
`state/secret-key`, `state/auth-header`, `MODEL_REVISION`, `DRAFT_REVISION`,
`SOURCE_MANIFEST.sha256` e `dflash-draft/`. Pesos, venv e cache são reconstruíveis.

A remoção é deliberada: pare ou faça bootout do agente, remova o symlink
`~/bin/muse-glimmer-15-30b`, apague as conexões dos clientes e então delete o diretório do perfil.

---

## 14. Checklist de aceitação

- [ ] `pip check` passa e os dois modos do verificador passam;
- [ ] o listener é `*:8088` e o endereço da LAN responde;
- [ ] uma requisição sem Bearer é negada;
- [ ] `/v1/models` anuncia `muse-glimmer-15-30b` com `max_model_len: 262144`;
- [ ] o smoke devolve conteúdo, `reasoning_content` vem separado e o log mostra `kind=dflash2`
      com contagens de aceitação;
- [ ] o canário 5k/30k/60k recupera a agulha;
- [ ] os clientes usam `prompt + output`, com margem de compactação;
- [ ] o rollback para 32768 foi ensaiado antes de depender de 262144.

---

## 15. Referências

- Base oficial: <https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B>
- Checkpoint fixado: <https://huggingface.co/mlx-community/Muse-Glimmer-1.5-30B-oQ4e/tree/a1db109ecb5c61a0d95db69aa093311d5c7a0165>
- Draft DFlash-2 fixado: <https://huggingface.co/kaisers/Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit/tree/5cff2e6493d8983b9d8510efc8163f3bd4696238>
- oMLX `v0.8.7`: <https://github.com/jundot/omlx/releases/tag/v0.8.7>
- oMLX `v0.8.6rc1` (perfil Qwen4): <https://github.com/jundot/omlx/releases/tag/v0.8.6rc1>
