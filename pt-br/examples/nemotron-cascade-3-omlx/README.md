# Nemotron Cascade 3 30B-A3B no M3 Max — um perfil oMLX isolado

> [English](../../../examples/nemotron-cascade-3-omlx/README.md) · **Português**

**Data de referência:** 22 de dezembro de 2026
**Hardware medido:** MacBook Pro com Apple M3 Max, GPU de 40 núcleos e 128 GB de memória unificada
**Sistema/runtime:** macOS 15 ou superior, Python 3.12, oMLX `0.8.7`
**Modelo local:** `nemotron-cascade-3-30b`
**API:** `http://127.0.0.1:8089/v1`

Este bundle instala o `Nemotron-Labs-Cascade-3-30B-A3B` — modelo híbrido Mamba-2 + MoE de 128
especialistas + atenção GQA esparsa da NVIDIA, com ~3B parâmetros ativos, contexto de 1M tokens e
pós-treinamento voltado a código agêntico — junto com uma cabeça Multi-Token Prediction (MTP) depth-3
da comunidade, em diretório, porta e verificador próprios. Nada nos perfis existentes muda,
incluindo `qwen4-35b-omlx` na porta 8087 e `muse-glimmer-15-30b` na porta 8088.

```text
MrKingLollipop/Nemotron-Labs-Cascade-3-30B-A3B-oQ4e-MTP
@ 4f6692d7dc506b2a839419c6937febe0c1b03c59
```

O checkpoint é uma quantização comunitária `oQ4e` do `nvidia/Nemotron-Labs-Cascade-3-30B-A3B`
feita por `dsif2012`, com cabeça `mtp.*` enxertada e destilada por KL on-policy a partir do
`NVIDIA-Nemotron-3.5-Lightning-30B-A3B`. Apenas a revisão escolhida e seus arquivos são
autenticados aqui; equivalência tensor a tensor com o BF16 oficial não é provada.

---

## 1. Checkpoint e runtime

O tronco é um build misto 4/8 bits `oQ4e`: base affine group-64 4 bits nos experts roteados, com
118 tensores elevados a 8 bits group-64 (embeddings, todos os 23 mixers Mamba, todas as 6 camadas
de atenção, todos os 23 shared experts e `lm_head`), 763 tensores indexados em 5 shards, 18,87 GiB
de pesos. O quinto shard (`model-00005`) carrega 34 tensores `mtp.*` (0,70 GiB): um bloco de fusão
estilo EAGLE mais um bloco MoE ReLU² de 128 experts. A quantização é calibrada por imatrix.

Arquitetura (`nemotron_h`): 52 camadas no padrão
`MEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEMEM*EMEMEMEME` — 23 camadas Mamba-2, 23 camadas MoE
(128 experts roteados, 6 selecionados por token, 1 shared expert, ReLU²,
`routed_scaling_factor=2.5`) e 6 camadas de atenção GQA (32 cabeças, 2 KV, `head_dim=128`). Hidden
2688, vocab 131072, `rope_theta=10000`, contexto nativo `1048576`, `eos_token_id=[2, 11]`. Só as 6
camadas de atenção mantêm KV cache crescente; as camadas Mamba guardam estado de tamanho constante,
então contextos longos ficam baratos.

O runtime é o oMLX `0.8.7` (lançado em 18 de dezembro de 2026), a mesma wheel fixada do perfil Muse.
Ele traz suporte MTP nativo para `nemotron_h` (`omlx/patches/mlx_lm_mtp/nemotron_h_model.py` e
`nemotron_h_chain.py`) com drafting depth-k e rollback, e o `mlx-lm 0.32.3.dev8` inclui a
implementação `nemotron_h`. `trust_remote_code` fica `false`; os arquivos
`configuration_nemotron_h.py`/`modeling_nemotron_h.py` do checkpoint servem para Transformers, não
são executados pelo caminho MLX.

Licença: o card oficial declara OpenMDW-1.1. Os metadados do repo `oQ4e` também dizem
`openmdw-1.1`, enquanto o card do derivado `oQ4e-MTP` diz NVIDIA Open Model License — confira antes
de redistribuir. Os pesos derivados não são publicados pela NVIDIA.

---

## 2. Resultado esperado

- checkpoint `oQ4e-MTP` fixado de 18,87 GiB (`4f6692d`) com 34 tensores MTP embutidos;
- venv Python 3.12 isolado com oMLX `0.8.7` e seu snapshot exato de dependências;
- contexto operacional de `262144` tokens (o checkpoint declara `1048576`), saída limitada a `8192`,
  `prompt + output <= contexto` aplicado pela fachada;
- MTP nativo ativado com profundidade adaptativa máxima 3 (`mtp_enabled: true`,
  `mtp_adaptive_max_depth: 3`), sem draft DFlash;
- concorrência de até duas requisições com chunked prefill, cache de prefixo SSD de 40 GB, `HOME`
  privado e estado relativo ao `HOME`;
- seis rotas de inferência/estado atrás de Bearer, sem rotas de admin/MCP/download;
- listener em `0.0.0.0:8089` para uso na LAN;
- rede de saída negada por `sandbox-exec`.

### O que não está incluído

- visão ou áudio: o checkpoint é só texto;
- o contexto completo de 1M: `262144` é a janela operacional, e `32768` continua como perfil de
  rollback;
- draft DFlash externo: o drafter BF16 oficial
  `leventct/Nemotron-Labs-Cascade-3-30B-A3B-DFlash2` é empacotado para ExLlamaV3/SGLang, não MLX;
  este bundle usa a cabeça MTP destilada embutida;
- parser de raciocínio por gramática: `reasoning_parser` é null; o raciocínio é extraído dos blocos
  `<think>...</think>` do template pelo parser genérico do oMLX;
- benchmarks de qualidade, estabilidade de longa duração, comportamento térmico.

### MTP e o guard de posição

A fachada segura mantém o mesmo guard de posição/saída especulativa dos perfis Qwen4 e Muse. O guard
limita a profundidade adaptativa pelo output e pelas posições restantes do contexto, confere o offset
do cache da cabeça MTP e desliga o atalho de materialização de fronteira quando ele anexaria um token
não admitido. O patch `nemotron_h_chain` usa o mesmo contrato de chain do BatchGenerator que o
Qwen3.5, então o guard se aplica sem mudança. A amostragem segue a orientação do upstream:
`temperature=1.0`, `top_p=0.95`, `top_k` desligado, `force_sampling=true` (para que um cliente com
`temperature=0` ainda amostre), `preserve_thinking=true`, `cache_reasoning_output=true`.

---

## 3. Resultados medidos

Registrado em 22 de dezembro de 2026 no hardware de referência com Qwen4 e Muse parados (ambos
foram parados a pedido do usuário antes da instalação). São medições únicas de uma máquina, não uma
campanha de benchmark; o host também roda VMs do VMware Fusion, que moveram o teto do guard de
memória balanceado entre 39 e 46 GB durante a sessão.

| Medição | Resultado |
|---|---|
| Descoberta do modelo | estimativa 19,19 GB; 18,92 GB carregados com MTP, 18,17 GB com MTP desligado |
| Memória do processo | 13,9 GiB residente ocioso; teto do guard balanceado 39,3–45,8 GB dinâmico |
| Smoke (`Diga OK`, `chat-fast`, 1 token) | `OK`, 16,9 tok/s reportado (token curto único) |
| Sanidade de raciocínio (capital do Brasil, thinking ligado) | `A capital do Brasil é Brasília.`; 82 tokens de raciocínio a 68,1 tok/s; `reasoning_content` separado |
| Tool calling (`get_weather`, Recife) | `tool_calls` `get_weather{"city":"Recife"}`, `finish_reason=tool_calls`, via `qwen3_coder` |
| Aceitação MTP, 128 tokens amostrados (temp 1.0, seed 42, thinking off) | 35,9% aceitos em depth 1, 1,38 tok/ciclo; prompt de raciocínio chegou a 44,6%; o controlador adaptativo ficou em `d1` nesta prosa |
| Decode, 1 requisição, MTP ligado (máx adaptativo 3) | 81,8 tok/s no servidor; 74,4 tok/s efetivos na parede (repetição 81,0 / 73,3) |
| Decode, 1 requisição, MTP desligado | 95,8 tok/s no servidor; 85,1 tok/s efetivos (repetição 94,9 / 84,9) |
| Decode, 2 concorrentes, MTP ligado | 73,2 tok/s por requisição no servidor; 61,6 efetivos por requisição; 122,6 tok/s agregados |
| Decode, 3 concorrentes, MTP ligado | 73,2 tok/s por requisição no servidor; 57,7 efetivos; 99,6 tok/s agregados |
| Decode, 5 concorrentes, MTP ligado | 73,2 tok/s por requisição no servidor; 30,9 efetivos; 109,3 tok/s agregados |
| Decode, 2 concorrentes, MTP desligado | 73,2 tok/s por requisição no servidor; 62,1 efetivos; 123,7 tok/s agregados |
| TTFT quente, prompt de 366 tokens com 360 em cache | 0,10 s |
| Prefill frio, prompt de 366 tokens | 1,5 s (~244 tok/s) |
| Guard de memória no load | 19,19 GB de 39,3–45,8 GB de limite dinâmico balanceado |

O MTP foi **mais lento** que o caminho simples para prosa aberta nesta máquina (74–82 vs 85–96
tok/s com uma requisição): a aceitação ficou em 35–45%, então o controlador adaptativo manteve
depth 1 e o custo do verify superou o token bônus ocasional. O card do autor em M5 Max reporta 121,1
tok/s com MTP contra 112,6 sem em prompts de código com 68% de aceitação; a cabeça depth 3 deve
render mais em código previsível que em raciocínio livre. MTP desligado é configuração suportada
via `mtp_enabled`, mas o verificador deste bundle espera o estado ligado documentado.

O tempo de parede com 5 concorrentes inclui agendamento mais frio e variância de EOS; o decode por
requisição no servidor ficou estável em 73,2 tok/s enquanto o throughput efetivo caiu.

### Comparação com Qwen4-35B-A3B e Muse-Glimmer-1.5-30B na mesma máquina

O Qwen4 é MoE de 35B com 3B ativos; o Cascade 3 é híbrido Mamba-2/MoE de 31,6B com ~3B ativos; o
Muse Glimmer é denso de 29,6B. O bundle Qwen4 com MTP continua o perfil mais rápido em uma
requisição em prosa/código aberto; o Cascade 3 fica perto do Qwen4 em concorrência 2, com payload
muito menor e só texto; o Muse Glimmer agora roda no Splash 1.9.1 (o baseline oMLX 0.8.7 fica no
[bundle oMLX](../muse-glimmer-15-30b-omlx/README.md) e na nota abaixo).

| Medição | Nemotron Cascade 3 | Qwen4-35B-A3B | Muse Glimmer 1.5 (Splash) |
|---|---:|---:|---:|
| 1 requisição, decode | 81,8 tok/s servidor (MTP on) / 95,8 (off) | 111,3 tok/s servidor (MTP on) / 98,2 (off) | 29–43 tok/s efetivos prosa/código; 114–132 JSON (low effort) |
| 2 concorrentes, por requisição | 73,2 tok/s | 65,3 tok/s (MTP off) | 36,8 tok/s efetivos (serializado; ~29 tok/s agregado na parede) |
| 5 concorrentes, por requisição | 73,2 tok/s | 38,3 tok/s (MTP off) | 35,9 tok/s efetivos em média (serializado; ~28 tok/s agregado na parede) |
| Agregado, 2 concorrentes | 122,6 tok/s | 129,9 tok/s | ~29 tok/s na parede |
| Agregado, 5 concorrentes | 109,3 tok/s | 185,8 tok/s | ~28 tok/s na parede |
| Payload | 18,87 GiB | 32,8 GiB | 19,15 GiB total (15,6 GiB texto carregado; visão ignorada) + 1,7 GB draft INT4 |
| KV de contexto em 262144 | ~0,4 GB em 66K (6 camadas de atenção, 2 KV heads) | tabela n-gram de 20B domina | ~1,8 GB INT8 (13 camadas globais, 2 KV heads; camadas deslizantes BF16) |
| Contexto | 1M nativo, 262144 operacional | 262144 | 1M nativo, 262144 operacional |

**A quantização não é idêntica.** Os três usam a família `oQ4e` — base 4 bits affine grupo 64 com
tensores selecionados elevados a mais bits — mas as misturas de elevação e a precisão efetiva
diferem: Qwen4 4,96 bits/peso (753 tensores elevados: 4/32, 6/64, 8/64, 8/128), Nemotron Cascade 3
~5,13 bits/peso (118 tensores elevados para 8/64, quant comunitário calibrado por imatrix), Muse
Glimmer 5,52 bits/peso (103 tensores elevados: 98 em 5/64, 5 em 6/64, oQ4e comunitário
`mlx-community`). O Muse também mantém em disco uma torre de visão BF16 não carregada e um draft
DFlash2 INT4 separado. A diferença de decode vem principalmente da arquitetura (denso de 29,6B lê
todos os pesos por token contra ~3B ativos dos dois MoEs), não da diferença de bits.

Benchmarks de fornecedor do card da NVIDIA (autorreportados, não reproduzidos aqui): SWE Verified
75,7, Terminal-Bench 2.1 85,3, DeepSWE v1.1 55,4, NL2Repo 55,6, AIME26 93,8, LiveCodeBench v6 84,2,
GPQA-Diamond 84,8, HLE (sem tool) 15,4. Contra o Qwen4 na mesma tabela, o Cascade 3 fica atrás em
DeepSWE (55,4 vs 61,8) e Terminal-Bench 4.1 (18,5 vs 21,2), à frente em NL2Repo (55,6 vs 51,7), e
levemente atrás em Terminal-Bench 2.1 (85,3 vs 85,7). Contra o Muse, AIME26 é 93,8 vs 94,7.

Não medido: canários de contexto longo, contexto 1M, evals de qualidade, comportamento térmico,
exatidão de prefix-cache multi-turno. Tool calling, separação de raciocínio, API Anthropic do
roteador (non-stream, stream, `tool_use`, `thinking`) e acesso LAN foram verificados ao vivo.

### Escala por tamanho de contexto (22 de dezembro de 2026)

Mesmo perfil, MTP ligado, `enable_thinking=true`, agulha no meio (~50%) de um prompt de enchimento
repetido. O prompt foi enviado pela rota normal de chat; `cached` é o reúso do cache de prefixo/SSD
da execução de tamanho anterior (o prefixo de enchimento era compartilhado). Todas as requisições
retornaram HTTP 200.

| Tamanho do prompt | Tokens de prompt | Em cache | Prefill (sem cache) | Taxa de prefill | Decode | Agulha |
|---|---:|---:|---:|---:|---:|---|
| Pequeno ~30k (frio) | 30.004 | 0 | 36,9 s | 812 tok/s | 44,5 tok/s (execução de 10 tokens) | perdeu com thinking off; com thinking on em 27–30k achada em `reasoning_content` |
| Pequeno ~30k (cache quente) | 30.003 | 29.998 | 0,08 s | 60,6 tok/s reportado pelo prompt | 83,6 tok/s (256 tokens) | achada em `reasoning_content`; saída bateu `max_tokens` antes da resposta visível |
| Médio ~120k | 120.006 | 26.624 (22%) | 197,7 s | 472 tok/s | 39,0 tok/s (256 tokens) | achada em `reasoning_content`; saída bateu `max_tokens` antes da resposta visível |
| Grande ~260k | 259.998 | 59.392 (23%) | 648,6 s (10,8 min) | 309 tok/s | 33,5 tok/s (180 tokens) | achada em `reasoning_content` e `content` (`NEMOTRON_CASCADE-4417-SIGMA`) |

O prefill desacelera conforme o número de tokens sem cache cresce (812 → 472 → 309 tok/s, cerca de
2,6× de 30k para 260k) e o decode em contexto longo cai de ~82 tok/s em 30k para 39 tok/s em 120k e
33,5 tok/s em 260k, enquanto o estado Mamba fica constante e só as 6 camadas de atenção crescem o KV
cache. Uma requisição totalmente fria de 120k/260k nessas taxas levaria cerca de 4,2 min / 14 min;
os tempos acima reutilizaram 22–23% do prefixo de execuções anteriores. Memória: 19,19 GB reportados
pelo oMLX, `phys_footprint_peak` 25 GB, teto do guard balanceado 72,7–75,5 GB; o cache de prefixo SSD
cresceu para 11 GB (19 arquivos). Um limite de 256 tokens gasto todo em thinking impediu a resposta
visível final em 30k quente e 120k; em 260k a resposta terminou em 180 tokens. A recuperação da
agulha em 30k com thinking desligado e limite de 10 tokens falhou ("Não há códigos secretos em sua
mensagem."), então o thinking melhorou a recuperação nesta sonda.


### Escala de contexto entre os três modelos (22 de dezembro de 2026; Muse remedido em 23 de dezembro de 2026)

Mesmo script, construção de prompt, posição da agulha, `temperature=1.0`, `top_p=0.95`,
`max_tokens=256`, thinking ligado, uma requisição por vez, cache SSD de cada perfil limpo antes da
sua rodada. Cada modelo tokenizou o prompt com o próprio tokenizer para o mesmo alvo nominal. As
execuções de 120k e 260k reutilizaram o prefixo de enchimento compartilhado do tamanho anterior
(10–23% em cache) nos três modelos; as taxas de prefill são sobre tokens sem cache. As linhas do
Muse agora usam o Splash 1.9.1 no mesmo checkpoint `oQ4e` com o assistente DFlash2 INT4 empacotado
da Meta; o baseline anterior em oMLX 0.8.7 está na nota de rodapé.

| Tamanho | Modelo | Tokens de prompt | Cache/reúso | Prefill | Prefill tok/s | Decode tok/s | Parede | Agulha |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 30k | Qwen4-35B-A3B | 30.015 | 0 | 21,9 s | 1.374 | 81,2 | 23,3 s | content + reasoning |
| 30k | Nemotron Cascade 3 | 30.003 | 0 | 32,1 s | 934 | 69,1 | 35,9 s | reasoning (cap de thinking) |
| 30k | Muse Glimmer 1.5 (Splash) | 30.133 | 128 (0%) | 80,3 s | 374 | 46,3 | 85,8 s | reasoning (cap de thinking) |
| 120k | Qwen4-35B-A3B | 120.015 | 12.288 (10%) | 85,8 s | 1.256 | 71,8 | 87,4 s | content + reasoning |
| 120k | Nemotron Cascade 3 | 120.006 | 14.336 (12%) | 190,5 s | 555 | 44,1 | 196,4 s | reasoning (cap de thinking) |
| 120k | Muse Glimmer 1.5 (Splash) | 120.136 | 14.976 (12%) | 558,7 s | 188 | 33,8 | 566,3 s | reasoning (cap de thinking) |
| 260k | Qwen4-35B-A3B | 260.019 | 57.344 (22%) | 216,0 s | 938 | 44,7 | 218,9 s | content + reasoning |
| 260k | Nemotron Cascade 3 | 259.998 | 59.392 (23%) | 660,2 s | 304 | 32,7 | 665,9 s | content + reasoning |
| 260k | Muse Glimmer 1.5 (Splash) | 260.147 | 44.992 (17%) | 1.586,9 s | 136 | 19,9 | 1.599,9 s | reasoning (cap de thinking) |

Legenda:

- **Tamanho** — faixa nominal do prompt (30k, 120k ou 260k tokens); cada modelo tokenizou o mesmo
  texto de enchimento com o próprio tokenizer.
- **Modelo** — perfil local medido; Qwen4 com MTP desligado, Nemotron com MTP embutido ligado, Muse
  com Splash 1.9.1 + DFlash2 INT4 + divisão ANE das FFNs.
- **Tokens de prompt** — total real de tokens de prompt reportado pelo servidor na requisição.
- **Cache/reúso** — tokens de prefixo reutilizados de uma requisição anterior; o percentual é sobre
  os tokens de prompt. No Muse Splash é o KV casado (`reuse_end_tokens`); o `cached_tokens` de
  estado foi 128 em 30k e 15.104 em 120k/260k, enquanto a deduplicação de KV reutilizou 14.976/44.992.
- **Prefill** — tempo do início da requisição até o primeiro token gerado (`own prefill` no Splash;
  `prompt_eval_duration` no oMLX), sobre tokens sem cache.
- **Prefill tok/s** — tokens de prompt sem cache avaliados por segundo de prefill
  (`(prompt - reutilizado) / prefill`).
- **Decode tok/s** — tokens gerados por segundo na fase de decode, sobre os 102–256 tokens produzidos.
- **Parede** — tempo total de parede da requisição, incluindo prefill, decode e overhead de stream.
- **Agulha** — se o código secreto colocado perto do meio do prompt apareceu no `content` visível,
  no `reasoning_content`, ou nos dois; "cap de thinking" significa que o limite de 256 tokens
  acabou dentro do raciocínio antes de emitir resposta visível.

*Baseline anterior do Muse em oMLX 0.8.7:* 30k 189,9 s de prefill / 159 tok/s / decode 15,3 /
parede 204,8 s; 120k 812,2 s / 130 / 15,9 / 828,4 s; 260k 2.122,1 s / 95 / 13,5 / 2.141,3 s (KV
reutilizado 128 / 14.336 / 59.392). O Splash melhora o Muse 2,36×/1,45×/1,34× no prefill e
3,0×/2,1×/1,5× no decode em 30k/120k/260k.

Perfis como configurados na rodada: Qwen4 perfil de duas sessões com MTP desligado (34,44 GB
reportados, teto do guard 51–58 GB), Nemotron Cascade 3 com MTP embutido ligado (19,19 GB, guard
68–69 GB), Muse Glimmer sob Splash 1.9.1 com DFlash2 INT4, KV INT8, ativações BF16 e divisão ANE
das FFNs (19,9 GB reais, pico 20,1 GB, teto Metal automático de 113,1 GB; 4 lanes). Os tempos de
parede incluem os 102–256 tokens gerados; o Qwen4 terminou respostas visíveis em 102–119 tokens, o
Nemotron usou 180–256 tokens quase todos de raciocínio, o Muse 226–256 quase todos de raciocínio. O
tempo até o primeiro token é a coluna de prefill.

Em 260k, uma requisição real espera ~3,6 min no Qwen4, ~11 min no Nemotron e ~26,5 min no Muse
(Splash; era ~35 min no oMLX); o Qwen4 é 2,2–3,1× mais rápido até o primeiro token que o Nemotron e
3,7–7,3× que o Muse (Splash), enquanto o Nemotron é 2,4–2,9× mais rápido que o Muse (Splash). Qwen4
e Nemotron decodificam a 33–81 tok/s em contexto longo; o Muse é denso e decodifica a 46/34/20
tok/s em 30k/120k/260k no Splash (era 13–16 tok/s). Os três recuperaram a agulha em 260k; só Qwen4
e Nemotron também terminaram a resposta visível dentro de 256 tokens.


### Três requisições concorrentes (22 de dezembro de 2026; Muse remedido em 23 de dezembro de 2026)

Qwen4 e Nemotron configuram `max_concurrent_requests: 2`, então a terceira requisição simultânea
espera na fila do scheduler. O Muse Splash permite 4 lanes, mas o scheduler ainda faz prefill de uma
requisição por vez para vazão, então os requests também enfileiram em passos de prefill. Medido com
três prompts frios (~24k–27k tokens cada, nonces distintos, thinking ligado, `max_tokens=64`)
enviados ao mesmo tempo:

| Modelo | Tokens de prompt cada | TTFT req 1 / 2 / 3 | As 3 terminaram | TTFT frio único no mesmo tamanho | Escala total |
|---|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B | 25.795 | 39,5 s / 39,6 s / 59,5 s | 60,3 s | ~18,8 s | 3,2× |
| Nemotron Cascade 3 | 27.180 | 43,7 s / 46,5 s / 71,4 s | 72,2 s | ~29,1 s | 2,5× |
| Muse Glimmer 1.5 (Splash) | 23.688 | 69,9 s / 153,9 s / 248,0 s | 249,3 s | ~70 s | 3,6× |
| *Muse Glimmer 1.5 (oMLX, antigo)* | *24.752* | *297,3 s / 297,3 s / 459,4 s* | *462,8 s* | *~156 s* | *3,0×* |

Para Qwen4 e Nemotron as duas primeiras dividem a GPU e terminam em cerca de 2× o prefill de uma
requisição; a terceira espera uma vaga e termina em cerca de 3×. O Splash serializa o prefill do
Muse em ~70–82 s por requisição, com o decode se sobrepondo ao prefill seguinte; as três terminam
em 249,3 s, 1,86× mais rápido que o total do Muse oMLX antigo. O decode também cai enquanto duas
requisições dividem os lotes no Qwen4/Nemotron (decode do servidor no par: 26,6–64,9 tok/s no Qwen4
e 16,9 tok/s no Nemotron, voltando à taxa solo quando a terceira rodou sozinha); os três requests
do Muse Splash terminaram a 51,3 / 33,5 / 50,4 tok/s, bem acima dos 6,4–6,7 tok/s do par no oMLX.

Projeção de tempo para as três terminarem em 120k e 260k, usando os fatores medidos e prefill frio
único nas taxas sem cache medidas (sem cache de prefixo compartilhado entre as três):

| Modelo | 30k | 120k | 260k |
|---|---:|---:|---:|
| Qwen4-35B-A3B | ~70 s | ~5,1 min | ~14,8 min |
| Nemotron Cascade 3 | ~80 s | ~9,0 min | ~35,7 min |
| Muse Glimmer 1.5 (Splash) | ~5,2 min | ~28 min | ~80 min |
| *Muse Glimmer 1.5 (oMLX, antigo)* | *~9,5 min* | *~46 min* | *~2 h 18 min* |

Subir `max_concurrent_requests` para 3 no Qwen4/Nemotron iniciaria as três juntas, mas cada uma das
duas primeiras esperaria ~3× o tempo único em vez de ~2×; o tempo total fica praticamente igual
porque o trabalho de prefill na GPU é o mesmo. A política de 2 vagas mantém duas requisições com
menor latência e deixa a terceira na fila. O Splash já tem 4 lanes e ainda serializa o prefill do
Muse para vazão; o ganho dele vem do prefill mais rápido, não de prefills longos paralelos.


### Roteador e Claude Code

O roteador local do Claude Code reconhece `nemotron*` e encaminha para `http://127.0.0.1:8089` com
modelo `nemotron-cascade-3-30b` e a chave de `~/models/nemotron-cascade-3/state/api-key`; nenhum
`reasoning_effort` é enviado (o template usa `enable_thinking`). O seletor de modelos do Claude Code
tem a opção "Nemotron Cascade 3 30B (local)" em `~/.claude-pessoal/settings.json`. Reinicie o Claude
Code para carregar a nova opção.

---

## 4. Capacidade e disco

O guard de memória balanceado rejeita antes do swap (o teto dinâmico do tier safe fica abaixo do modelo de 19,19 GB quando outros apps seguram memória). Os pesos somam 18,87 GiB. Em `262144` tokens, só 6
das 52 camadas têm atenção KV com 2 KV heads; um cache KV de 66K tokens foi reportado em cerca de
0,38 GB no M5 Max. O custo adicional fica no estado Mamba (constante por sequência) e no cache de
prefixo em SSD.

O instalador exige **75 GiB livres**: checkpoint ~21 GiB, runtime ~1,5 GiB, cache de até 40 GB e
margem operacional.

---

## 5. Pré-requisitos

Use o usuário normal que vai rodar MLX/Metal. Não use `sudo`.

```bash
sw_vers
system_profiler SPHardwareDataType SPDisplaysDataType | head -20
df -h "$HOME"
lsof -nP -iTCP:8089 -sTCP:LISTEN    # deve estar vazio
brew install python@3.12            # se python3.12 não existir
```

O instalador repete o gate (Apple Silicon, 32 GB ou mais, macOS 15+, `python3.12`, porta livre,
LaunchAgent descarregado, disco livre) e falha fechado.

---

## 6. Instalação

```bash
cd examples/nemotron-cascade-3-omlx
./install.sh                                     # destino padrão: ~/models/nemotron-cascade-3
./install.sh --target /Volumes/fast/models/nemotron-cascade-3
./install.sh --skip-download                     # restaura sobre model/ já preenchido
```

O script baixa a wheel fixada, confere o SHA-256, monta o venv a partir de
`requirements-runtime.txt`, instala a wheel com `--no-deps`, baixa o checkpoint fixado, renderiza os
arquivos de estado owner-only, cria o alias do modelo e roda o verificador completo.

Final esperado:

```text
Install validated.
Profile: .../models/nemotron-cascade-3
Model:   nemotron-cascade-3-30b
API:     http://127.0.0.1:8089/v1
```

A verificação completa relê e faz hash de ~19 GB; espere cerca de meio minuto na máquina de
referência.

---

## 7. Verificação

```bash
PROFILE="$HOME/models/nemotron-cascade-3"
"$PROFILE/nemotron-cascade-3-30b" verify            # criptográfico completo
"$PROFILE/nemotron-cascade-3-30b" verify --quick    # estrutural, usado a cada start
"$PROFILE/runtime/venv/bin/python" -m pip check
```

`--quick` confere versões, estrutura, tamanhos, configuração, isolamento, rotas e regressões do
guard sem reler os shards.

---

## 8. Primeiro start e smoke

```bash
nemotron-cascade-3-30b start
nemotron-cascade-3-30b status
nemotron-cascade-3-30b chat "Responda somente com a palavra OK."
nemotron-cascade-3-30b chat-fast "Responda somente com a palavra OK."
```

Confirme o bind e o modelo anunciado:

```bash
curl -s http://127.0.0.1:8089/v1/models \
  -H "@$HOME/models/nemotron-cascade-3/state/auth-header" | python3 -m json.tool
lsof -nP -iTCP:8089 -sTCP:LISTEN
```

O contexto anunciado é `262144`; os logs devem reportar o patch `nemotron_h` MTP chain no load.
`chat` mantém o thinking ligado; `chat-fast` desliga
(`chat_template_kwargs.enable_thinking=false`).

### Acesso de outra máquina

```bash
KEY="$(cat ~/models/nemotron-cascade-3/state/api-key)"
curl -s http://192.168.2.148:8089/v1/models -H "Authorization: Bearer $KEY"
```

O perfil faz bind em `0.0.0.0:8089`; o sandbox nega apenas sockets de saída.

### Sub keys por convidado

`state/settings.json` começa com `auth.sub_keys: []`. Adicione sub keys nomeadas (só hash) para
convidados e mantenha a chave dona em `state/api-key`, como nos bundles Qwen4 e Muse.

### Canário de contexto longo

```bash
"$PROFILE/runtime/venv/bin/python" "$PROFILE/context-canary.py"
```

Grava `context-canary-results.json` ao lado do script.

---

## 9. Operação diária

```bash
nemotron-cascade-3-30b start | stop | restart | status
nemotron-cascade-3-30b logs              # log do servidor
nemotron-cascade-3-30b launcher-logs     # log de bootstrap/launcher
nemotron-cascade-3-30b url               # http://127.0.0.1:8089/v1
```

---

## 10. Open WebUI e OpenCode

```bash
"$PROFILE/runtime/venv/bin/python" "$PROFILE/wire-open-webui.py"
```

Registra `http://127.0.0.1:8089/v1` como conexão compatível OpenAI com prefixo
`nemotron-cascade`, cria a linha `nemotron-cascade.nemotron-cascade-3-30b` e adiciona o grant de
leitura para todos. Reinicie o Open WebUI depois. Para qualquer cliente OpenAI use
`http://127.0.0.1:8089/v1` com modelo `nemotron-cascade-3-30b` e a chave de `state/api-key`.

---

## 11. Autostart

```bash
sed "s|__PROFILE_ROOT__|$PROFILE|g" \
  "$PROFILE/com.local.nemotron-cascade-3.plist.template" \
  > "$HOME/Library/LaunchAgents/com.local.nemotron-cascade-3.plist"
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.local.nemotron-cascade-3.plist"
```

Descarregue com `launchctl bootout "gui/$(id -u)/com.local.nemotron-cascade-3"`.

---

## 12. Rollback para 32K

Edite `state/settings.json` (`sampling.max_context_window` e
`sampling.max_context_window_policy`) e `state/model_settings.json` (`max_context_window`) para
`32768`, mantenha o cache SSD de 40 GB ou 20 GB, reinicie e rode `verify --quick`. O verificador
aceita `32768` ou `262144` e exige a política de cache de 40 GB em `262144`.

---

## 13. Atualização e remoção

Para atualizar, instale em um novo `--target` e troque o symlink após a verificação; nunca repare um
bundle ativo in-place. Para remover, pare o perfil, descarregue o LaunchAgent se instalado e apague o
diretório de destino (e `~/bin/nemotron-cascade-3-30b`). Nenhum estado compartilhado é tocado.

---

## 14. Checklist de aceitação

- [ ] `verify` passa em modo criptográfico completo;
- [ ] `verify --quick` passa no start;
- [ ] `/health` retorna 200 e `/v1/models` anuncia `nemotron-cascade-3-30b` com `262144`;
- [ ] `/v1/chat/completions` sem auth retorna 401;
- [ ] LAN `192.168.2.148:8089` retorna 200 com a chave dona;
- [ ] raciocínio aparece em `reasoning_content`, não em `content`;
- [ ] tool calling devolve bloco `tool_use` por wrapper OpenAI/Anthropic;
- [ ] aceitação MTP e velocidade de decode registradas na seção 3;
- [ ] perfis Qwen4 (`8087`) e Muse (`8088`) ainda sobem sem mudança.

---

## 15. Referências

- Card do modelo: <https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B>
- Tronco `oQ4e`: <https://huggingface.co/dsif2012/Nemotron-Labs-Cascade-3-30B-A3B-oQ4e>
- Checkpoint `oQ4e-MTP` usado aqui: <https://huggingface.co/MrKingLollipop/Nemotron-Labs-Cascade-3-30B-A3B-oQ4e-MTP>
- Drafter DFlash2 BF16 oficial (ExLlamaV3/SGLang): <https://huggingface.co/leventct/Nemotron-Labs-Cascade-3-30B-A3B-DFlash2>
- oMLX: <https://github.com/jundot/omlx>
