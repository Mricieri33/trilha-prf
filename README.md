# Coordenadas PRF

Guia de estudo para a PRF (Polícia Rodoviária Federal), com um perfil de Inglês e outro de Espanhol, e para a PMPR (Polícia Militar do Paraná, banca FGV), com a prova, as metas e o que estudar nas leis. O plano por dia da PMPR vem do curso 190194 do Gran (pré-edital, 68 dias; rever quando sair o edital).

## O que tem
- **Coordenadas**: dia a dia, onde clicar no Gran, quais aulas, PDF e caderno de questões. Botão "Abrir curso no Gran" em cada perfil.
- **Diário**: questões feitas e acertos por atividade. O % e a meta de 80% saem sozinhos.
- **Resumo**: % de acertos por dia e na semana.
- **Documentos por dia**: na tela "Resumo inteligente e flashcards Anki", um bloco por dia só com os arquivos da matéria (resumo, PDF, flashcards).
- **Tutorial**: aba para rever o passo a passo (15 passos com caixa em foco, setas do teclado e Esc), que também abre sozinho na primeira visita.
- **Resumo inteligente e flashcards Anki**: resumo inteligente de cada aula (pegadinhas, decorar, dúvidas "antes e agora", fonte oficial), com PDF e baralho `.apkg` prontos para baixar, e a ficha de conferência de cada erro do Gran.

## Como usar
```
./iniciar.sh            # abre http://127.0.0.1:8765
python3 -m coordenadas --porta 8800 --sem-navegador
```
Instalação: `pip install -r requirements.txt` (genanki e reportlab). Python 3.10 ou mais novo.
O que você anota no Diário fica em `dados/` (pasta ignorada pelo Git). Para outra pasta: variável `COORDENADAS_DADOS`.

## Regras do projeto
- O app **nunca acessa o Gran**: sem login, sem coleta. As coordenadas são montadas por leitura manual e ficam embutidas em `coordenadas/dados/perfis.json`.
- Nada para importar à mão: perfis e resumos já vêm no pacote. Só o `.apkg` é importado no Anki.
- Resumos seguem o padrão aprovado e só trazem o que tem fonte oficial. O que não tem fonte fica em "Itens em dúvida".
- Cada erro do Gran tem uma ficha: gabarito pela lei, referência oficial e veredito (Confere com a lei, Erro do Gran, Informação antiga ou A confirmar).
- Os cartões do Anki têm identificador fixo: importar de novo atualiza, não duplica.

## Como acrescentar uma aula
1. Crie `coordenadas/dados/resumos/<id>.json` no mesmo formato de `ctb-art-1-4.json`.
2. Aponte `"resumo": "<id>"` na linha da coordenada em `perfis.json`.

## Testes
`python3 -m unittest discover -s tests`

## Instalar como app (ícone no PC e no celular)

- **PC (Chrome ou Edge):** com o app rodando, abra http://127.0.0.1:8765 e clique no ícone de instalar na barra de endereço (ou menu, "Instalar Trilha PRF"). Vira um ícone com janela própria. O servidor precisa estar rodando para abrir os dados.
- **Celular:** o celular não alcança o 127.0.0.1 do PC. Rode com `python3 -m coordenadas --rede` e abra no celular o endereço do PC pela rede (ex.: IP do Tailscale). Para instalar no celular o Chrome exige HTTPS; sem HTTPS dá para criar o atalho, mas não o app completo.
- Variável `COORDENADAS_HOSTS` (nomes separados por vírgula) libera nomes de máquina extras no modo rede.

## Salvamento e backup (tudo local)

- **Salvamento:** cada alteração é gravada na hora em `dados/` (um arquivo por perfil), de forma atômica (arquivo temporário e troca), para não corromper se o computador desligar no meio.
- **Arquivos:** PDFs e flashcards (APKG) ficam em `arquivos/PDFs/<Matéria>/<Tema> - Resumo.pdf` e `arquivos/FLASHCARDS/<Matéria>/<Tema> - Flashcards.apkg`, dentro do projeto. São gerados ao abrir o app e a cada download; os botões com ícone de pasta abrem as pastas no computador; "Atualizar arquivos" (tela Resumo inteligente e flashcards Anki) refaz tudo. A pasta não vai para o GitHub.
- **Atualizar (a cada pull):** `./atualizar.sh` para o servidor, baixa a versão nova (`git pull`), confere as dependências e liga de novo. Se você usa o serviço do `autostart.sh`, ele para e religa o serviço. Seus dados (`dados/`, `backup/`, `arquivos/`) não são mexidos.
- **Ligar sozinho com o computador (Linux):** `./autostart.sh instalar` cria um serviço do seu usuário que liga o servidor ao entrar e reinicia se cair (depois é só abrir http://127.0.0.1:8765). `./autostart.sh instalar-atalho` faz o app ligar e abrir o navegador ao entrar. `./autostart.sh remover` desfaz, `status` mostra se está rodando.
- **Backup:** cópias datadas ficam em `backup/`, dentro do projeto. Automático ao abrir o app e depois de salvar (no máximo 1 a cada 5 minutos), mais o botão "Fazer backup agora" na tela Backup. Guarda os últimos 30.
- **Restaurar:** na tela Backup, "Restaurar" volta os dados daquele momento e antes guarda uma cópia do estado atual (tipo "Antes de restaurar").
- **Arquivo danificado:** se um arquivo de dados ficar ilegível, o app guarda a cópia ruim (`.corrompido-<hora>`) e volta o backup mais recente, em vez de apagar tudo.
- As pastas `dados/` e `backup/` não vão para o GitHub (estão no `.gitignore`). Para levar seus dados a outro computador, copie as duas pastas.
- Variáveis opcionais: `COORDENADAS_DADOS` e `COORDENADAS_BACKUP` mudam as pastas.
