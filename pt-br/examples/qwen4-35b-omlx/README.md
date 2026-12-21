# Qwen4-35B-A3B no M3 Max — perfil oMLX isolado

> [English](../../../examples/qwen4-35b-omlx/README.md) · **Português**

**Data de referência:** 10 de dezembro de 2026
**Hardware medido:** MacBook Pro com Apple M3 Max, GPU de 40 núcleos e 128 GB de memória unificada
**Sistema/runtime:** macOS 15 ou superior, Python 3.12, oMLX `0.8.6rc1`
**Modelo local:** `qwen4-35b-omlx`
**API:** `http://127.0.0.1:8087/v1`

Este bundle instala o `Qwen/Qwen4-35B-A3B` — modelo de mistura de especialistas do tipo
visão-linguagem, 35B parâmetros totais e 3B ativados, com embedding n-gram de 20B e cabeça MTP de
2B — em diretório, porta e verificador próprios. Nada nos perfis existentes muda.

```text
mlx-community/Qwen4-35B-A3B-oQ4e-mtp
@ b2ba2a33a33b9885ec2795ad418bcf54735499d1
```

O checkpoint do `mlx-community` é uma quantização `oQ` de terceiros que declara
`Qwen/Qwen4-35B-A3B` como base. Apenas a revisão escolhida e seus arquivos são autenticados aqui; a
equivalência tensor a tensor com o BF16 oficial não é provada.

---

## 1. Por que oQ4e e não FP8

FP8 não é plug-and-play nesta stack. O `Qwen/Qwen4-35B-A3B-FP8` existe e é oficial, mas é um
checkpoint vLLM em blocos 128×128 (`quant_method: fp8`). O MLX não o carrega direto: chegar ao MLX
exige uma conversão local com `oQ --bits 8` sobre ~63 GB, que termina no mesmo tamanho do `oQ8e` já
publicado — ou seja, FP8 compra trabalho, não bytes.

| Bundle | Payload | Residente com offload SSD do n-gram | Bits/peso efetivos |
|---|---:|---:|---:|
| `mlx-community/…-oQ4e-mtp` (usado aqui) | 35,2 GB | 20,9 GB | 4,96 |
| `mlx-community/…-oQ8e-mtp` | 62,1 GB | 36,3 GB | 8,74 |
| `Qwen/Qwen4-35B-A3B-FP8` | ~63 GB | n/a (exige conversão) | 8,0 |

Com 3B parâmetros ativados, o decode é limitado pelo subconjunto de especialistas ativo e pelas
linhas n-gram que cada token toca — não pelo peso total. Oito bits, portanto, custam cerca de o dobro
de tráfego de memória para um delta de qualidade pequeno em MoE, além de consumirem o espaço que a
janela de 262144 tokens usa para KV.

Use `oQ8e` só se a qualidade nas suas próprias avaliações exigir claramente e você aceitar 62 GB
residentes. Para um FP8 de verdade, converta `Qwen/Qwen4-35B-A3B-FP8` com `oQ --bits 8` em um perfil
separado; nada aqui é específico de FP8.

---

## 2. Resultado esperado

- checkpoint oQ4e de precisão mista (base 4 bits affine g64, 753 tensores elevados para 4/32, 6/64,
  8/64 e 8/128) com 76 tensores MTP embutidos, ~35,2 GB de payload;
- venv Python 3.12 isolada com oMLX `0.8.6rc1`;
- Lightning MTP desligado (`mtp_enabled: false`) para duas sessões de código concorrentes; a
  profundidade 3 fica configurada para uso em sessão única;
- contexto operacional de `262144` tokens (o checkpoint declara 1048576), saída limitada a `8192`,
  `prompt + output <= contexto` imposto pela fachada;
- concorrência de até duas requisições com prefill fatiado, cache de prefixo de 40 GB no SSD, `HOME`
  privado e estado relativo ao `HOME`;
- seis rotas de inferência/estado atrás de Bearer, sem rotas de admin/MCP/download;
- o listener escuta `0.0.0.0:8087` para outras máquinas da LAN usarem a API;
- rede de saída negada por `sandbox-exec`.

### O que não está incluído

- requantização do BF16 ou do checkpoint FP8;
- visão. O checkpoint traz torre de visão e arquivos de processador, mas o perfil é servido como
  texto pela fachada;
- YaRN / 1M. `262144` é a janela operacional; o nativo 1048576 não é tentado;
- benchmarks de qualidade, estabilidade de longa duração, comportamento térmico.

### Trust Remote Code

O checkpoint entrega tokenizer e renderização de chat em Python (`tokenization_qwen4.py`,
`processing_qwen4.py`, `qwen4_detector.py`). O perfil por isso define `trust_remote_code: true`,
diferente dos perfis Qwen3.8 e Ornith. Esses arquivos executam dentro do sandbox e depois da
autenticação da revisão fixada.

---

## 3. Resultados medidos

Registrados em 10 de dezembro de 2026 no hardware de referência, com o checkpoint oQ4e. As linhas de
decode em requisição única foram tomadas com MTP ligado; a tabela de concorrência abaixo cobre os
dois ajustes. São medições isoladas de uma máquina, não uma campanha de benchmark.

| Medição | Resultado |
|---|---|
| Carga do modelo | 21,5 GiB residentes após a primeira requisição |
| Decode, geração de 300 tokens | 117,9 tok/s |
| Mediana de decode, prosa de 128 tokens (3 reps, temp 0) | 123,7 tok/s |
| Mediana de decode, código de 128 tokens (3 reps, temp 0) | 146,1 tok/s |
| Mediana de decode, português de 128 tokens (3 reps, temp 0) | 118,7 tok/s |
| Tempo até o primeiro token, mediana | 0,22 s |
| Determinismo, prompt idêntico a temp 0 | byte a byte em 3 reps |
| Prefill frio, prompt de 111813 tokens | 1191 tok/s, 94,2 s |
| Aceitação de MTP, prompt curto (execução com MTP ligado) | 66,7 % (8/12), profundidade d1=4/7, d2=3/3, d3=1/2 |
| Prefill, prompt de 31 tokens | 60,6 tok/s |
| Tool call via `/v1/chat/completions` | `tool_calls` devolvido, argumentos bem formados |
| Separação de pensamento | `reasoning_content` preenchido, `content` limpo |
| Sanidade aritmética (`17*23`) | `391` |
| Recuperação de agulha, prompt de 18216 tokens | encontrada, 1108 tok/s de prefill, 16,4 s |
| Recuperação de agulha, prompt de 109196 tokens | encontrada, 1171 tok/s de prefill, 93,2 s |
| Recuperação de agulha, prompt de 218069 tokens | encontrada, 945 tok/s de prefill, 230,7 s |
| Prompt de 308881 tokens | rejeitado corretamente, `context_length_exceeded` |

Os números de prefill são frios (processo novo, sem cache de prefixo). Repetir os mesmos prompts com
cache quente passa de 100000 tok/s, então não os leia como regime permanente. O canário pede 400
tokens de saída porque neste checkpoint um teto curto é consumido inteiro pelo raciocínio.

### Concorrência (medido em 20 de dezembro de 2026)

O decode por requisição é limitado pela banda de memória. O decode em lote compartilha a leitura de
pesos entre as linhas, então o agregado sobe com a concorrência enquanto o por requisição cai. O MTP,
que ganha em uma requisição, perde com duas ou mais linhas porque o ciclo de verificação em lote
custa mais do que os rascunhos economizam; por isso o perfil vai com MTP desligado e duas
requisições concorrentes.

| Medição (prompts de 128 tokens, temp 0) | MTP ligado | MTP desligado |
|---|---|---|
| 1 requisição, decode no servidor | 111,3 tok/s | 98,2 tok/s |
| 2 concorrentes, agregado | 80,2 tok/s | **129,9 tok/s** |
| 2 concorrentes, por requisição | 40,3 tok/s | **65,3 tok/s** |
| 2 concorrentes, TTFT mediano | 0,89 s | **0,35 s** |
| 3 concorrentes, agregado / por requisição (MTP desligado) | — | 155,1 / 51,7 tok/s |
| 5 concorrentes, agregado / por requisição | 114,8 / 23,1 tok/s | 185,8 / 38,3 tok/s |
| 5 prompts concorrentes de ~6400 tokens, TTFT / agregado | 21,4 s / 20,5 tok/s | 19,8 s / 24,4 tok/s |

A memória durante cinco requisições concorrentes ficou em 34,4 GB de um limite de 77,1 GB. O prefill
agregado é compartilhado em ~1500 tok/s, então prompts longos e frios escalam com o número de sessões
simultâneas; o cache de prefixo no SSD torna os turnos seguintes baratos.

Não medido: benchmarks de qualidade, estabilidade de longa duração, comportamento térmico,
comparação com os perfis 27B ou 9B.

## 4. Capacidade e disco

O Qwen4 tem 35B totais com 3B ativados: os pesos dominam, não o KV. O cache de 40 GB no SSD e a
janela `262144` são dimensionados para **128 GB**; o guard de memória `safe` rejeita antes do swap.

A tabela n-gram de 20B é o maior custo isolado (12,8 GB em 4 bits). Aqui ela fica residente. Definir
`qwen4_ple_ssd_offload: true` em `state/model_settings.json` a move para o SSD e derruba os pesos
residentes para 20,9 GB, ao preço de uma leitura por linha tocada — vale em Macs menores, não é
necessário com 128 GB.

O instalador exige **85 GiB livres**: checkpoint ~33 GiB, runtime ~1,5 GiB, cache de até 40 GB e
margem operacional.

---

## 5. Pré-requisitos

Use o usuário normal que rodará MLX/Metal. Não use `sudo`.

```bash
sw_vers
system_profiler SPHardwareDataType SPDisplaysDataType | head -20
df -h "$HOME"
lsof -nP -iTCP:8087 -sTCP:LISTEN    # deve estar vazio
brew install python@3.12            # se python3.12 faltar
```

O instalador repete o gate (Apple Silicon, 32 GB ou mais, macOS 15+, `python3.12`, porta livre,
LaunchAgent descarregado, disco livre) e falha fechado.

---

## 6. Instalação

```bash
cd pt-br/examples/qwen4-35b-omlx
./install.sh                                     # destino padrão: ~/models/qwen4-35b-omlx
./install.sh --target /Volumes/fast/models/qwen4-35b-omlx
./install.sh --skip-download                     # restore sobre model/ já preenchido
```

O script baixa o wheel fixado, verifica o SHA-256, cria a venv a partir de
`requirements-runtime.txt`, instala o wheel com `--no-deps`, baixa a revisão fixada, gera os arquivos
de estado somente-owner, cria o link do modelo e roda o verificador completo.

Saída esperada no final:

```text
Install validated.
Profile: .../models/qwen4-35b-omlx
Model:   qwen4-35b-omlx
API:     http://127.0.0.1:8087/v1
```

A verificação completa relê e calcula hash de ~33 GB; conte vários minutos.

---

## 7. Verificação

```bash
PROFILE="$HOME/models/qwen4-35b-omlx"
"$PROFILE/qwen4-35b-omlx" verify            # criptográfica completa
"$PROFILE/qwen4-35b-omlx" verify --quick    # estrutural, usada em todo start
"$PROFILE/runtime/venv/bin/python" -m pip check
```

O `--quick` confere versões, estrutura, tamanhos, configuração, isolamento, rotas e regressões de
guard sem reler os shards.

---

## 8. Primeira subida e smoke

```bash
qwen4-35b-omlx start
qwen4-35b-omlx status
qwen4-35b-omlx chat "Responda somente com a palavra OK."
```

Confirme o bind e o modelo anunciado:

```bash
PROFILE="$HOME/models/qwen4-35b-omlx"
lsof -nP -iTCP:8087 -sTCP:LISTEN
curl --fail --silent --show-error -H @"$PROFILE/state/auth-header" \
  http://127.0.0.1:8087/v1/models | python3 -m json.tool
```

Exija listener em `*:8087`, Model ID `qwen4-35b-omlx`, `max_model_len: 262144` e
`max_tokens: 8192`.

A autenticação deve falhar fechada:

```bash
curl --silent --output /dev/null --write-out '%{http_code}\n' \
  -H 'Content-Type: application/json' http://127.0.0.1:8087/v1/chat/completions \
  --data '{"model":"qwen4-35b-omlx","messages":[{"role":"user","content":"teste"}],"max_tokens":1}'
```

Esperado `401` ou `403`.

### Acesso a partir de outra máquina

O perfil escuta em todas as interfaces porque a máquina está numa LAN confiável. Do outro host:

```bash
KEY='<conteúdo do arquivo api-key>'
curl -H "Authorization: Bearer $KEY" http://192.168.2.233:8087/v1/models
```

O firewall de aplicação do macOS já permite conexões de entrada para o interpretador fixado
(`/usr/libexec/ApplicationFirewall/socketfilterfw --getappblocked <python>`); se um dia bloquear,
`sudo /usr/libexec/ApplicationFirewall/socketfilterfw --add <python>` reabre.

**Exposição:** o transporte é HTTP puro. A chave Bearer trafega em claro na LAN, então quem farejar o
segmento e tiver a chave ganha acesso de inferência. Não há TLS, não há rate limit e a concorrência é
dois. Em rede não confiável, mantenha loopback e use túnel SSH: defina `BIND_HOST = "127.0.0.1"` em
`secure_server.py`, `"host": "127.0.0.1"` em `state/settings.json` e as duas expectativas do
verificador, e reinicie.

### Sub chaves por convidado

O oMLX aceita chaves Bearer extras em `auth.sub_keys` do `state/settings.json`, ao lado da chave
principal em `state/api-key`. Nenhuma rota extra é exposta, então some ou remova editando o arquivo e
reiniciando. Mantenha o arquivo com modo `600`; as chaves ficam em claro ali.

```bash
qwen4-35b-omlx stop
python3 -I - <<'PY'
import json, secrets, datetime, pathlib
p = pathlib.Path.home() / "models/qwen4-35b-omlx/state/settings.json"
d = json.load(open(p))
k = "sk-qwen4-" + secrets.token_hex(24)
d["auth"].setdefault("sub_keys", []).append(
    {"key": k, "name": "convidado", "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
)
json.dump(d, open(p, "w"), indent=2)
print(k)
PY
qwen4-35b-omlx start
```

A chave principal continua funcionando; chave errada ou ausente devolve `401`. Para revogar um
convidado, remova a entrada em `auth.sub_keys` e reinicie. O convidado usa os mesmos endpoints `/v1`
do dono.

### Evidência de MTP

```bash
grep -E 'MTP|mtp' "$PROFILE/state/logs/server.log" | tail -20
```

Exija uma linha de ativação nomeando este modelo e ao menos um resumo de requisição. `mtp_enabled=true`
sozinho não prova que o caminho rodou. O perfil padrão de duas sessões tem MTP desligado, então
essas linhas só aparecem depois de ligar `mtp_enabled: true` em `state/model_settings.json` e
reiniciar.

### Canário de contexto longo

```bash
"$PROFILE/runtime/venv/bin/python" "$PROFILE/context-canary.py"
```

Envia prompts de 5k/30k/60k palavras (18k/109k/218k tokens) com agulha e grava
`context-canary-results.json`. Rode sem outra requisição em voo.

---

## 9. Operação diária

```bash
qwen4-35b-omlx start | stop | restart | status | logs | launcher-logs
qwen4-35b-omlx chat "prompt"           # temperatura 1.0
qwen4-35b-omlx chat-medium "prompt"
qwen4-35b-omlx chat-fast "prompt"
```

---

## 10. Open WebUI e OpenCode

Ambos consomem o mesmo endpoint de loopback. Injeção da chave por arquivo:

```text
URL:       http://127.0.0.1:8087/v1
API Key:   conteúdo de ~/models/qwen4-35b-omlx/state/api-key
Model ID:  qwen4-35b-omlx
```

Open WebUI, no mesmo Mac: `Admin Settings → Connections → OpenAI`, prefixo `local`, filtro
`qwen4-35b-omlx`, ID resultante `local.qwen4-35b-omlx`. Em Docker, use `host.docker.internal` em vez
de `127.0.0.1`.

O `wire-open-webui.py` faz o mesmo sem interação: adiciona a conexão
(`http://127.0.0.1:8087/v1`, prefixo `qwen4`), uma linha de modelo visível e grant de leitura
curinga. Rode com o serviço do WebUI parado.

Compactação, com a mesma margem de 16384 tokens dos outros perfis:

```dotenv
ENABLE_CONTEXT_COMPACTION=true
CONTEXT_COMPACTION_MODEL='local.qwen4-35b-omlx'
CONTEXT_COMPACTION_TOKEN_THRESHOLD=245760
CONTEXT_COMPACTION_TOKEN_CAP=245760
CONTEXT_COMPACTION_RETENTION_PERCENTAGE=40
```

OpenCode: bloco de provider com
`"apiKey": "{file:~/models/qwen4-35b-omlx/state/api-key}"`, `"context": 262144`, `"output": 8192` e
`"reserved": 16384`.

---

## 11. Autostart

```bash
qwen4-35b-omlx stop
PROFILE="$HOME/models/qwen4-35b-omlx"
PLIST="$HOME/Library/LaunchAgents/com.local.qwen4-35b-omlx.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed "s#__PROFILE_ROOT__#$PROFILE#" \
  "$PROFILE/com.local.qwen4-35b-omlx.plist.template" > "$PLIST"
plutil -lint "$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
```

Sem `KeepAlive`: um crash não reinicia o modelo pesado. Remova com `launchctl bootout` e `rm`, o que
não toca nos pesos.

---

## 12. Rollback para 32K

```bash
qwen4-35b-omlx stop
qwen4-35b-omlx context 32768
qwen4-35b-omlx start
```

O `context` reescreve os dois JSONs de forma transacional e só conclui se o verificador rápido passar.
Ajuste os clientes (`context: 32768`, `reserved: 8192`; WebUI threshold/cap `24000`) antes de reabrir
o uso. Voltar exige `context 262144` e os valores dos clientes restaurados.

---

## 13. Atualização e remoção

O bundle é um perfil congelado: para atualizar, instale em outro diretório, verifique, faça o smoke e
só então promova. Preserve `state/settings.json`, `state/model_settings.json`, `state/api-key`,
`state/secret-key`, `state/auth-header`, `MODEL_REVISION` e `SOURCE_MANIFEST.sha256`. Pesos, venv e
cache são reconstruíveis.

A remoção é deliberada: pare ou faça bootout do agente, remova o symlink `~/bin/qwen4-35b-omlx`,
apague as conexões dos clientes e só então exclua o diretório do perfil.

---

## 14. Checklist de aceite

- [ ] `pip check` passa e os dois modos do verificador passam;
- [ ] listener em `*:8087` e o endereço da LAN responde;
- [ ] requisição sem Bearer é negada;
- [ ] `/v1/models` anuncia `qwen4-35b-omlx` com `max_model_len: 262144`;
- [ ] o smoke retorna conteúdo; o log mostra MTP só quando `mtp_enabled: true`;
- [ ] o canário 5k/30k/60k recupera a agulha;
- [ ] os clientes usam `prompt + output`, com margem de compactação;
- [ ] o rollback para 32768 foi ensaiado antes de depender de 262144.

---

## 15. Referências

- Base oficial: <https://huggingface.co/Qwen/Qwen4-35B-A3B>
- FP8 oficial (fonte de conversão, não usada aqui): <https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8>
- Checkpoint fixado: <https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ4e-mtp/tree/b2ba2a33a33b9885ec2795ad418bcf54735499d1>
- oMLX `v0.8.6rc1`: <https://github.com/jundot/omlx/releases/tag/v0.8.6rc1>
