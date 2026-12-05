# GX4000 — candidato experimental LLAPI 1.2

Esta integração acrescenta duas portas LLAPI ao fork experimental
[renaudguerin/Amstrad_MiSTer](https://github.com/renaudguerin/Amstrad_MiSTer),
base `665977e7cb7304fe68ea62bdd758af6640b48573`. O repositório de destino é
`MiSTer-LLAPI/GX4000_MiSTer`, ramo `feature/llapi12-upstream-20261205`.

O fork mantém compatibilidade incompleta de CPC/Plus/GX4000. Este trabalho
acrescenta entradas LLAPI; não resolve nem valida as limitações de emulação
descritas no [README original](../README.md) e nos [problemas conhecidos](../docs/known-issues.md).
Não há uma base LLAPI anterior de GX4000 identificada: a proveniência declara
`llapi_parent_commit: null`. O transporte 1.2, o adaptador e o mailbox são
reutilizados byte a byte das integrações já revistas.

## Menu e arranque

O menu principal mostra **LLAPI 1.2 - Default On**. Com configurações a zero,
as duas portas tentam LLAPI e usam o perfil **GX4000 LLAPI 1/2**. O banner
identifica a versão e o valor por defeito; não afirma que existem comandos
ligados, nem que LLAPI continua selecionado depois de escolher USB.

Em **LLAPI Inputs**, cada porta oferece quatro escolhas manuais:

| Valor | Opção | Identidade e mapa do relatório |
|---|---|---|
| 0 | GX4000 LLAPI 1/2 | Exige ID 2; bit 0 → Fire 1, bit 1 → Fire 2; Fire 3 desligado |
| 1 | GX4000 LLAPI 2/1 | Exige ID 2; bit 1 → Fire 1, bit 0 → Fire 2; Fire 3 desligado |
| 2 | Digital LLAPI raw | Identidade aceite pelo transporte; bits 0/1/2 → Fire 1/2/3 |
| 3 | USB | Liberta essa porta LLAPI e conserva o caminho USB |

Os perfis usam o HAT normalizado para as quatro direções. Não convertem eixos
analógicos em direções. O perfil digital raw não promete o mapa nativo de
outros modelos de comando.
O transporte rejeita os IDs `0x00`, `0xF1`, `0xFE` e `0xFF`. Em particular,
este perfil raw não suporta Atari 2600 (ID 0 no DeviceBuddy).

O **ID GX4000 = 2** está documentado na
[API Bliss-Box](https://docs.google.com/document/d/12XpxrmKYx_jgfEPyw-O2zex1kTQZZ-NSBdLO2RQPRzM/edit)
e em [DeviceBuddy do ulao](https://github.com/ulao/DeviceBuddy/blob/ebebde02951e61784d5d69d52e54f45d07fdb6ca/bliss_box_api.js).
A estrutura dos bytes de botões/HAT está na [documentação de integração](https://bliss-box.com/pages/integration).
Não foi encontrada uma tabela primária que confirme a ordem física dos dois
botões GX4000. As opções **1/2** e **2/1** descrevem os bits do relatório e
permitem escolher a ordem manualmente; não representam uma validação física
do comando, cabo ou firmware. Esse ensaio continua pendente.

O **Controller Guide** mostra a última identidade recebida antes de abrir o
OSD: GX4000, Mega Drive, Master System, Atari 7800, outro LLAPI, ausência de
relatório, USB selecionado ou prioridade SNAC. A identificação nunca muda
o perfil. Como o protocolo pausa no OSD, a informação é explicitamente um
registo anterior à abertura do menu, não uma leitura contínua.

## Abrir como GX4000 sem substituir o Amstrad oficial

O futuro RBF deve ter o prefixo **GX4000_LLAPI12_Experimental** e ficar em
`_SNAC+LLAPI Enhanced/_Experimental`. O arquivo original dos relatórios de
compilação conserva `experimental/Amstrad.rbf`, porque esse é o nome do projeto
Quartus; o instalador atribui o nome GX4000 ao ficheiro distribuído.

Deve abrir-se o [atalho GX4000 LLAPI](GX4000_LLAPI12_Experimental.mgl), instalado
na mesma pasta experimental. O launcher aponta exclusivamente ao prefixo
GX4000 LLAPI e seleciona **Hardware → Plus model → GX4000**, usando o mesmo
mecanismo do [launcher original do fork](../docs/GX4000.mgl). Conserva a área
de jogos Amstrad e um nome próprio para as configurações.

O arranque direto do RBF conserva os valores de máquina do fork: uma
configuração nova pode iniciar como CPC. LLAPI está ativo por defeito em
qualquer modelo, mas a execução direta não equivale ao arranque GX4000 pelo
MGL. O seletor MGL requer um MiSTer Main com o suporte genérico documentado
no upstream (`e8e915a60cee`); em versões anteriores deve selecionar-se
**Plus model → GX4000**, aplicar reset e guardar a configuração manualmente.
Este port não inclui novos ROMs nem substitui o core Amstrad oficial.

## Entradas preservadas

O teclado, ratos, troca de jogadores, três botões USB, modelos CPC/Plus,
carregamento CPR/CRO, ROM sets CRO, snapshots e avisos de gravação continuam
nas rotas nativas.
Os campos manuais usam `status[46:45]` e `status[48:47]`; o publicador de
configuração do fork preserva ambos durante as suas alterações de modelo e
som da cassete, sem interferir com **Plus Display** (`status[58:56]`).
As páginas LLAPI 7/8 e as máscaras do Guide são distintas dos controlos
nativos, incluindo a visibilidade do modelo pedido antes do reset (bit 12).
O menu **SNAC** existente mantém os valores Off/Player 1/Player 2.
Uma escolha SNAC diferente de Off tem prioridade e liberta os sinais LLAPI.

Sem um relatório válido compatível, ficam disponíveis as entradas USB. Um
relatório válido neutro ocupa a sua posição e não deixa passar botões USB
premidos. P2 sozinho continua jogador 2; com LLAPI apenas em P1, o primeiro
USB ocupa o jogador 2. Reset, OSD, seleção USB e SNAC interrompem a porta;
depois da interrupção é necessário um relatório novo.

## Evidência e limites

A suite própria cobre o decoder, o protocolo serial real com ACK0/ACK1, o
mailbox em duas relações de clock, as rotas nativas extraídas do top, a
persistência dos perfis, o menu e as constraints. A ponte transfere apenas
**15 bits de dados** por porta: identidade 8 + botões 3 + direções 4. Com valid,
request e acknowledge são **36 bounds de net** nas duas portas. Os oito
guards de preservação estão limitados ao mailbox; os SDC nativos não mudam.

Os testes do fork são obrigatórios por `AGENTS.md`. O índice inclui a suite
LLAPI e o workflow executa a seleção nativa com o Verilator 5.052 fixado pelo
fork, antes de iniciar Quartus. A seleção inclui seis benches nativos,
entre eles o novo carregador de ROM clássico, além da suite LLAPI.
A receita recusa compilar sem os dois recibos aceites,
nativo e funcional, ligados aos ficheiros atuais.

Quartus, uso de recursos, timing, CDC físico completo e hardware têm de ser
avaliados a partir dos resultados reais. Um RBF gerado é conservado mesmo
quando a compilação ou o timing falham; isso não o torna aceite. Os flags
`physical_cdc_passed`, `candidate_accepted` e `stable_accepted` permanecem
falsos, e `hardware_validation` permanece `pending`.

Ver [receita de compilação](BUILD-RECIPE.md) e [plano de ensaio físico](HARDWARE-TEST.pt.md).
