# GX4000 LLAPI 1.2 — ensaio físico pendente

Registar modelo/revisão da BlisSTer, firmware de cada porta, cabo DB9, comando,
MiSTer Main, SHA da fonte/RBF e título/CRC do cartucho. A identificação GX4000
é ID 2; a ordem física dos dois botões ainda não foi confirmada pela evidência
disponível. Os testes sintéticos não substituem este ensaio.

1. Abrir o MGL **GX4000_LLAPI12_Experimental** com configuração nova. Confirmar
   **Plus model → GX4000**, banner **LLAPI 1.2 - Default On** e as duas escolhas
   manuais em **GX4000 LLAPI 1/2**. Confirmar o método manual em Main antigo.
2. Com um comando na porta 1, verificar quatro direções, diagonais, repouso,
   os dois botões individualmente e em conjunto. Registar qual ordem raw
   corresponde a Fire 1/Fire 2; escolher **1/2** ou **2/1** manualmente. Não
   promover a ordem física a validada sem esta observação.
3. Repetir com apenas a porta 2 e confirmar que continua jogador 2; depois
   testar as duas portas simultaneamente. Um comando neutro não deve herdar
   botões premidos num comando USB. Desligar/religar cada comando e verificar
   libertação e recuperação sem teclas presas ou dados da ligação anterior.
4. Abrir o **Controller Guide**. Confirmar o nome/ID observado antes do OSD,
   retenção durante a pausa do protocolo e atualização depois de fechar e
   reabrir. Trocar de identidade não pode alterar a escolha manual. Confirmar
   também ausência de relatório, USB selecionado e prioridade SNAC.
5. Selecionar USB nas duas portas; verificar os três botões USB, teclado,
   troca de jogadores e rato nos modos CPC aplicáveis. Selecionar SNAC no
   menu original e confirmar prioridade exclusiva, mantendo os valores
   manuais LLAPI guardados. Ao regressar a LLAPI exigir relatório novo.
6. Aplicar reset, carregar outro CPR e alternar CPC/Plus/GX4000. Verificar
   persistência dos perfis e avisos nativos de snapshots. Alternar **Display**
   entre todas as opções Plus sem alterar os perfis, e alterar os perfis sem
   alterar Display. Com Plus model pedido como Off, confirmar a visibilidade
   imediata de Model/CRTC/Firmware language antes de aplicar reset. Uma falha
   de jogo deve ser comparada com a mesma base upstream sem LLAPI: a compatibilidade
   incompleta do fork continua declarada.

Guardar resultados por porta e por modo, incluindo falhas. Até à revisão dos
relatórios reais e destes ensaios, manter `hardware_validation: pending`,
`physical_cdc_passed: false` e a distribuição exclusivamente experimental.
