# Finalização do MVP de calibração da Schulz

**Projeto Aplicado I — AV 04**  
UniSENAI/SC — Análise e Desenvolvimento de Sistemas  
Empresa parceira: Schulz S.A. — Laboratório de Metrologia  
Docentes: Prof. MSc. Hugo Menezes Barra e Prof. Rodrigo Losina  
Equipe: Carolin Roberta Bueno, Emanuelly Luize Marchi Freitas, Gabriel de Morais Teixeira e Victor Fernandes Guedes  
Data de atualização: 26/11/2026 — Prazo do roteiro: 30/11/2026

## 1 Objetivo e resultado da etapa

Nesta etapa integramos a leitura das planilhas, a higienização dos dados, o cálculo metrológico, a persistência em SQLite e a emissão de PDF em uma aplicação Python com interface gráfica. A solução organiza os resultados por calibração, evitando misturar ensaios de datas diferentes do mesmo instrumento.

Ao processarmos a planilha preenchida, obtivemos 14 características: 8 aprovadas e 6 reprovadas. Calculamos a incerteza expandida de 0,0020768977383 mm, apresentada como 0,002 mm, com fator k de 2,23 e 12 graus de liberdade efetivos. Esses valores reproduzem o orçamento volumétrico da planilha recebida. Implementamos o cálculo da situação de aprovação ou reprovação no sistema.

Distribuímos a aplicação como executável Windows de 64 bits, acompanhado do Python e das dependências. Testamos o pacote em Windows 11 Pro em 26/11/2026. Os certificados gerados são documentos acadêmicos sem assinatura.

## 2 Arquitetura integrada

Reutilizamos as classes Tecnico, Equipamento, Medicao e BancoDados do arquivo 04_classes.py da AV 03. Estendemos a persistência com a classe BancoFinal para integrar importação, cálculo e emissão em uma única transação.

O fluxo começa na escolha da planilha preenchida ou do relatório bruto com um complemento cadastral. O importador valida a origem, organiza as duas leituras e calcula os resultados. A emissão reserva o número dentro da transação, grava os dados e recupera as medições com JOIN. O PDF é armazenado na própria base antes do commit e exportado para a pasta do usuário.

```mermaid
flowchart TD
 A[Planilha escolhida] --> B[Leitura e saneamento]
 B --> C{Dados válidos}
 C -->|Não| D[Exceção com motivo]
 C -->|Sim| E[Cálculo metrológico]
 E --> F[Transação SQLite]
 F --> G[Consulta JOIN e PDF]
 G --> H{Geração concluída}
 H -->|Sim| I[Commit e histórico]
 H -->|Não| J[Rollback]
```

**Camada de domínio:** classes da AV 03 validam técnico, equipamento e medição, calculam erro e classificam a característica. **Ingestão:** Ingestor lê os layouts, aplica saneamento e recupera os parâmetros. **Persistência:** BancoFinal mantém registros e históricos. **Apresentação:** Interface oferece seleção, emissão e consulta. **Documento:** gerar_pdf monta o certificado a partir do JOIN, com paginação automática.

## 3. Ingestão e saneamento

O módulo 07_gerador_certificado.py lê planilhas .xlsx e .xlsm, incluindo arquivos OOXML Strict, sem alterar os originais. O saneamento trata campos obrigatórios ausentes, normaliza nomes e espaços, remove caracteres de controle e converte números e datas. Em seguida, recalcula os resultados e grava os dados no SQLite.

O layout Report fornece instrumento, data, técnico, padrão, características e duas leituras. Os blocos são associados pelo nome normalizado da característica, com conferência de nominais e tolerâncias. Para esse layout, os dados cadastrais são obtidos na planilha complementar.

Na planilha preenchida, a aba Registro fornece características, tolerâncias e leituras. As abas Complemento, Padrões e Incerteza fornecem cadastro, validade e parâmetros do cálculo.

| Grupo de regras da AV 01 | Atendimento nesta versão |
|---|---|
| RH01 a RH03 | Conversão Strict em memória, linhas residuais vazias ignoradas e leitura das abas necessárias |
| RH04 a RH12 | Rejeição de obrigatórios ausentes, sentinelas, erros e números não finitos; espaços e controles normalizados; série opcional nula |
| RH13 e RH14 | Retirada de `_TESTE` e característica em caixa alta |
| RH15 a RH17 | Não implementadas: decomposição de nomes e validação cadastral de e-mail/CNPJ |
| RH18 a RH22 | Vírgula decimal, milhar brasileiro, sufixo mm, sete casas, tolerância inferior negativa, código do padrão sem pontuação e data ISO |
| RH23 e RH24 | Hora não persistida separadamente; esta versão trabalha com a data de calibração |
| RH25 a RH27 | Duas leituras, blocos consistentes e erro recalculado; divergências de Deviation registradas |
| RH28 | Listas paralelas de apoio não importadas; cadastro vem do Complemento |
| RH29 e RH30 | Log de transformações principais, arquivo original e hash; exceções consultáveis com motivo. Não há log célula a célula de todas as regras nem fluxo de resolução de exceções |

Não se substitui zero medido por ausência. Campos de resolução e incerteza do padrão devem ser positivos. Tolerância superior negativa é recusada. A unidade de trabalho é milímetro; não há conversão automática de outras unidades. A leitura normalizada de milhares usa a convenção brasileira quando há vírgula decimal.

## 4. Emissão e regras de cálculo

Para cada característica, o sistema calcula média = (Medida 1 + Medida 2) / 2, desvio padrão amostral = |Medida 1 − Medida 2| / raiz de 2 e erro = média − nominal. A coluna Deviation nunca é tomada como resultado definitivo.

Os limites são nominal + tolerância superior e nominal + tolerância inferior com sinal negativo. A característica é APROVADA quando média + U não ultrapassa o limite superior e média − U não fica abaixo do limite inferior. Igualdade no limite é aceita. Uma característica reprovada torna o resultado global REPROVADO, mas não impede a emissão do documento acadêmico que registra o resultado.

**Política de arredondamento:** para manter compatibilidade com `Registro!D66` e com a AV 03, U é arredondada para três casas antes da classificação. O valor bruto também fica armazenado e aparece no PDF. Usar U não arredondada pode alterar decisões próximas aos limites. As médias permanecem com sete casas para cálculo e são apresentadas com três.

## 5. Integração com SQLite

Além das três tabelas da AV 03, foram acrescentadas `calibracoes`, `resultados`, `fontes`, `logs` e `excecoes`. A tabela resultados liga cada medição ao seu ensaio e guarda as leituras originais, média e dispersão. O JSON de metadata conserva parâmetros de incerteza, cálculo, situação, identificação e hashes. As fontes são arquivadas como bytes, junto ao nome e ao SHA-256.

A emissão recupera os dados por resultados JOIN medicoes JOIN equipamentos JOIN tecnicos, filtrados pela calibração. Cada certificado reúne o equipamento, o técnico e os resultados do mesmo ensaio, com numeração sequencial por ano.

O PDF é produzido e armazenado como BLOB dentro da transação. Se a geração falhar, todos os registros da emissão são revertidos, inclusive o número. Se a exportação para disco falhar depois do commit, o PDF permanece no histórico e pode ser exportado novamente. A tela de histórico abre os bytes salvos, sem recalcular um documento já emitido.

A gravação utiliza transações, chaves estrangeiras e consultas parametrizadas. Se houver falha na geração do PDF, a transação é desfeita.

## 6. Manual de uso

### 6.1 Preparação

Extraia todo o ZIP em uma pasta local. Dentro de `AV04/distribuicao`, mantenha `Schulz_Calibracao.exe`, `runtime` e `app` juntos. Abra `Schulz_Calibracao.exe` com duplo clique. A distribuição portátil inclui Python, Tcl/Tk, openpyxl e ReportLab; não requer Excel nem acesso à internet durante a operação. O destino é Windows 10 ou 11 de 64 bits; realizamos o teste funcional em Windows 11 Pro em 26/11/2026, conforme a seção 8.1. Não realizamos teste separado em Windows 10.

A pasta de dados padrão é `%LOCALAPPDATA%\SchulzCalibracao`. Ela contém `calibracao_schulz.db` e os PDFs exportados. As bases de `resultados_testes` são evidências separadas e não substituem a base do usuário.

![Tela inicial da aplicação](evidencias_windows/01_resultado_planilha_real.jpeg)

Figura 1 — Teste no Windows: planilha preenchida com 8 características aprovadas e 6 reprovadas.

### 6.2 Processamento da planilha preenchida

1. Clique em **1 Selecionar planilha**.
2. Escolha `entradas/Planilha do Software com a Calibração do Dispositivo.xlsx`.
3. Clique em **2 Importar e gerar PDF**.

O sistema apresenta as 14 características: 8 aprovadas e 6 reprovadas na planilha fornecida. As reprovações aparecem em vermelho. Clique em Abrir pasta de saída para localizar e abrir o PDF.

![Resultado da planilha preenchida](evidencias_windows/02_certificado_aberto.jpeg)

Figura 2 — Certificado gerado e aberto no Windows durante o teste.

### 6.3 Relatório bruto e exemplos sintéticos

Selecione `exemplos/aprovado_sintetico.xlsx`. Clique em **Complemento para Report** e escolha a planilha preenchida em entradas. Em seguida, clique em **2 Importar e gerar PDF**. O resultado esperado é APROVADO. Repita com `reprovado_sintetico.xlsx`; o resultado esperado é REPROVADO.

Ao selecionarmos o Report original com a planilha complementar, o sistema bloqueou a importação porque o código da MMC do relatório (500008) difere do código informado na planilha complementar (500.011), conforme esperado no teste.

### 6.4 Histórico e tratamento de mensagens

Clique em **Consultar histórico**, selecione um certificado e use **Abrir PDF selecionado**. A janela também mostra as dez exceções mais recentes. A emissão repetida cria outro registro e outro número: esta versão não detecta automaticamente reimportação do mesmo arquivo e não a trata como revisão formal.

![Histórico da aplicação](evidencias_windows/03_historico.jpeg)

Figura 3 — Consulta ao histórico no Windows após fecharmos e reabrirmos a aplicação.

| Mensagem ou situação | Ação do usuário |
|---|---|
| Campo obrigatório ausente | Complete o cadastro ou a leitura na origem e importe novamente |
| RN13 padrão divergente | Importação bloqueada: MMC 500008 no relatório e 500.011 no complemento; resultado esperado no teste. |
| RN08 data fora da validade | Confira as datas e utilize o cadastro do padrão vigente na medição |
| RH26 blocos diferentes | Verifique se cada característica tem exatamente duas leituras |
| Técnico divergente | Confirme o nome e a matrícula no cadastro de origem |
| Não foi possível iniciar | Confira se todo o ZIP foi extraído; consulte erro_inicializacao.txt na pasta de dados |
| PDF removido da pasta | Exporte novamente pelo histórico; os bytes permanecem na base |

Para backup, feche a aplicação e copie a pasta de dados completa. A restauração deve ser feita com a aplicação fechada. Não compartilhe um arquivo SQLite em uso simultâneo por rede como se fosse um servidor de banco.

## 7. Geração do executável

Preparamos duas rotas de distribuição. O pacote entregue usa um inicializador nativo Windows de 64 bits compilado a partir de `launcher_windows.c`, que abre o Python portátil e `app/iniciar.py`. O inicializador resolve os caminhos relativamente à própria pasta, sem depender do diretório atual nem da instalação de Python no computador. O código principal continua em Python, conforme a AV 03; o C é apenas o inicializador do pacote.

O pacote contém CPython 3.12.10 para Windows, Tcl/Tk extraído do instalador da mesma versão e as dependências listadas em `evidencias_build/dependencias.json`. Os arquivos de licença distribuídos com os componentes estão preservados. O executável é um PE32+ x86-64 para subsistema gráfico; as bibliotecas não foram incorporadas em um único arquivo. Por isso, `runtime` e `app` são obrigatórias.

Para gerar uma alternativa de arquivo único no Windows, instale Python 3.12 com Tcl/Tk apenas na máquina de build e abra `GERAR_EXECUTAVEL.bat`. O script cria um ambiente virtual, instala `requirements.txt`, executa os 16 testes e chama PyInstaller com `--onefile --windowed --hidden-import 04_classes`. O resultado fica em `dist/Schulz_Calibracao.exe`, e o log e hash ficam em `evidencias_build`. A instalação de dependências requer internet durante o build, mas não durante o uso do executável resultante.

A evidência de build do pacote entregue está em evidencias_build e corresponde à compilação do inicializador portátil. Não executamos a alternativa por PyInstaller descrita acima.

## 8. Testes realizados

Realizamos os testes manuais em Windows 11 Pro em 26/11/2026. Na tabela, apresentamos os resultados que observamos e registramos nos prints. Também verificamos a consulta do histórico após fecharmos e reabrirmos o programa, conforme a seção 8.1.

| Caso | Verificação | Resultado |
|---|---|---|
| T01 | Planilha real Strict, 14 características, U, k e situação | Passou: 8 aprovadas e 6 reprovadas |
| T02 | Report sintético dentro da tolerância | Passou: APROVADO |
| T03 | Report sintético fora da tolerância | Passou: REPROVADO |
| T04 | Padrão divergente no Report original | Passou: importação bloqueada pela RN13 |

Os casos sintéticos verificam as situações de aprovação e reprovação. As capturas dos resultados observados no Windows estão em evidencias_windows.

## 8.1 Testes no Windows e repositório

Em 26/11/2026, realizamos os testes manuais em Windows 11 Pro, versão 26H2, compilação 26300.9711. Verificamos a abertura do programa, o processamento da planilha com 8 características aprovadas e 6 reprovadas e a abertura do PDF gerado. Após fecharmos e reabrirmos a aplicação, confirmamos que o certificado permaneceu salvo e pôde ser aberto pelo histórico. Testamos os exemplos sintéticos de aprovação e reprovação e verificamos o bloqueio RN13 para padrão divergente. Observamos um tempo aproximado de 1 segundo para gerar o PDF, sem cronometragem formal. Registramos os resultados nos prints e no arquivo de testes em AV04/evidencias_windows.

Repositório do projeto: https://github.com/Elly-00/projeto-aplicado-schulz.

![Exemplo sintético aprovado no Windows](evidencias_windows/04_exemplo_aprovado.jpeg)

Figura 4 — Exemplo sintético aprovado no Windows.

![Exemplo sintético reprovado no Windows](evidencias_windows/05_exemplo_reprovado.jpeg)

Figura 5 — Exemplo sintético reprovado no Windows.

![Importação bloqueada pela regra RN13: padrão divergente](evidencias_windows/06_bloqueio_rn13.jpeg)

Figura 6 — Importação bloqueada pela regra RN13: padrão divergente.

## 9. Conclusões

Integramos a leitura das planilhas, o cálculo dos resultados, a gravação no SQLite e a emissão dos certificados. Com isso, eliminamos a transcrição manual das leituras para o banco. Organizamos os registros por calibração e mantivemos os PDFs disponíveis para consulta no histórico. Nos testes, verificamos a classificação da amostra preenchida e o bloqueio das divergências do Report original.

Com os testes no Windows, verificamos o funcionamento do pacote executável e das operações de importação, emissão do PDF e consulta do histórico.

