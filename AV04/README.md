# MVP de calibração Schulz

Projeto Aplicado I — UniSENAI/SC — AV 04. Integração Python, SQLite, leitura Excel, cálculo volumétrico MMC e emissão de PDF.

Equipe: Carolin Roberta Bueno, Emanuelly Luize Marchi Freitas, Gabriel de Morais Teixeira e Victor Fernandes Guedes.

## Começar

1. Extraia o ZIP inteiro.
2. Abra `AV04/distribuicao/Schulz_Calibracao.exe` no Windows 64 bits. Mantenha `runtime` e `app` ao lado.
3. Selecione `AV04/entradas/Planilha do Software com a Calibração do Dispositivo.xlsx` e clique em Importar e gerar PDF.

Resultado esperado: **REPROVADO — 8 características aprovadas e 6 reprovadas**. U = 0,002 mm; k = 2,23. Os documentos são acadêmicos, sem assinatura ou validade de liberação industrial.

## Documentação

- `Documentacao_AV04.pdf`: documento consolidado.
- `AV04/08_mvp_final_manual.md`: manual editável, arquitetura, testes e limitações.
- `AV04/resultados_testes`: certificados de exemplo emitidos nos testes de desenvolvimento.
- `AV04/evidencias_windows`: prints e registro dos testes realizados no Windows.

## Desenvolver e gerar build

Na pasta AV04, instale as dependências de requirements.txt e execute `python 07_gerador_certificado.py`. Para os testes: `python 09_testes.py`.

No Windows, abra `GERAR_EXECUTAVEL.bat` para gerar a alternativa de arquivo único por PyInstaller. O script registra o build e interrompe em caso de falha.

O pacote portátil entregue usa CPython 3.12.10, Tcl/Tk e dependências locais com inicializador Windows compilado. **Testamos o pacote manualmente em Windows 11 Pro em 26/11/2026; consulte AV04/evidencias_windows/REGISTRO_TESTES.md.** 

## Dados originais e divergências

O Report bruto declara MMC 500008; o cadastro e o modelo usam 500.011. A aplicação bloqueia essa associação. Mantivemos os arquivos originais sem alterações. Para testes controlados do layout Report, use os arquivos sintéticos em exemplos com a planilha preenchida como complemento.

## Repositório

Atualizamos o repositório com os arquivos da AV04, preservando o histórico das entregas anteriores. 

Repositório do projeto: https://github.com/Elly-00/projeto-aplicado-schulz

