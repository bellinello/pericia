# Visualizador Pericial de WhatsApp

Página web local, com aparência do WhatsApp, para consultar e analisar backups extraídos de aparelhos. Tudo roda no navegador: nada é enviado pela rede e nada é gravado na pasta analisada.

## Como usar

1. Abra `dist/Visualizador_Pericial_WhatsApp.html` no Chrome, Edge ou Firefox (duplo clique; funciona offline).
2. Clique em **Selecionar pasta** ou arraste a pasta do caso para a página.
3. A pasta pode conter:
   - **iOS:** `ChatStorage.sqlite`, `ContactsV2.sqlite` / `Contacts.sqlite` e a pasta de mídia (`Message/Media/...` ou equivalente);
   - **Android:** `msgstore.db` (esquema novo `message`/`chat`/`jid` ou legado `messages`), `wa.db` e a pasta `Media` (WhatsApp Images, Voice Notes...);
   - opcionalmente um `manifesto_integridade.json` com SHA-256, que é conferido automaticamente.

Os bancos são identificados pelo cabeçalho SQLite e pelas tabelas, não pelo nome do arquivo.

## Funcionalidades

| Aba | O que faz |
| --- | --- |
| Conversas | Lista e visualização no estilo WhatsApp (bolhas, remetentes de grupo, áudio/vídeo/imagem inline), busca dentro da conversa, exportação CSV/HTML. Ao clicar numa mensagem, mostra os dados brutos (tabela, PK, stanza ID, timestamp original, JIDs, arquivo vinculado e critério do vínculo). |
| Busca global | Texto que ignora acentos, expressão regular, palavra inteira, filtros por conversa, remetente, direção, tipo, período, anexo, favoritas e marcadas. Exporta CSV e relatório HTML. |
| Mídias | Galeria de todos os arquivos da pasta, com vinculadas, órfãs e referências do banco sem arquivo. Visualizador com metadados, SHA-256 e conferência com o manifesto. |
| Análise | Totais, mensagens por mês, por hora e por dia da semana, mapa de calor, tipos, remetentes, palavras frequentes e frequência de termos (lista de palavras-chave), para todo o acervo ou por conversa. |
| Contatos | Agenda e interlocutores, grupos em comum. |
| Marcações | Marcar mensagens como evidência, com nota. Gera relatório HTML com dados do caso, hashes das fontes e das mídias marcadas. Faz backup e importação em JSON. |
| Banco de dados | Console SQL sobre uma cópia em memória de cada banco. |
| Fontes e integridade | SHA-256 dos bancos e das mídias, alerta de `-wal` não consolidado, indicadores de qualidade (timestamps implausíveis, vínculos ambíguos, divergência de tamanho) e log de processamento exportável. |

Os horários podem ser exibidos no fuso local ou em UTC (botão de relógio na barra lateral). O valor bruto do banco fica sempre visível nos detalhes da mensagem.

## Limitações

- Registros pendentes em arquivos `-wal` não são lidos. Consolide o banco numa cópia de trabalho antes, se for o caso.
- Quando o banco guarda só o nome do arquivo de mídia, o vínculo é feito pelo nome. Nomes repetidos são sinalizados como **ambíguos**.
- Os códigos de tipo de mensagem variam entre versões do WhatsApp. O código original aparece sempre junto do rótulo.
- A ferramenta serve para triagem e consulta. Não substitui a cadeia de custódia nem o laudo pericial.

## Desenvolvimento

- Código-fonte: `src/app.html` (abre direto pelo navegador e usa `vendor/`).
- `python build.py` gera o arquivo único em `dist/`, com sql.js 1.10.3 (WASM) embutido.
- `python -I tools/gerar_fixture.py <index.html de referência> <pasta media> <saída>` cria bancos de teste iOS e Android a partir do pacote de exemplo.
