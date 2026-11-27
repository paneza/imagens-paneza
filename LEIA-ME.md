# Imagens Paneza no GitHub

O GitHub baixa todas as fotos da planilha da Shopee, guarda neste repositório e gera
a mesma planilha com os links trocados para links seus.

## Passo a passo

1. No GitHub, crie um repositório **público** (ex.: `imagens-paneza`).
   Precisa ser público, senão os links não abrem para os marketplaces.
2. Clique em **Add file → Upload files** e arraste o **conteúdo** desta pasta
   (as pastas `.github`, `scripts`, `planilha` e este arquivo). Clique em **Commit changes**.
   - Se a pasta `.github` não aparecer (ela é oculta), crie pelo GitHub:
     **Add file → Create new file**, com o nome `.github/workflows/baixar-imagens.yml`,
     e cole o conteúdo do arquivo.
3. O upload da planilha já dispara o robô. Acompanhe na aba **Actions**
   (ou clique em **Run workflow** para rodar na mão). Leva uns 10–20 min.
4. Quando terminar, aparecem:
   - `imagens/<SKU>/...` → as fotos, separadas por SKU
   - `saida/shopee_midia_links_github.xlsx` → a planilha da Shopee com os links novos
   - `saida/de_para_links.csv` → link antigo × link novo, por SKU
   - `saida/falhas.csv` → as que não baixaram (se houver)

## Formato do link

```
https://raw.githubusercontent.com/SEU_USUARIO/imagens-paneza/main/imagens/5144KIT/sg-11134201-825bb-mvp0mbb3uqdmbd.jpg
```

## Planilhas novas

É só subir outra planilha da Shopee na pasta `planilha/`. O robô roda de novo e não
baixa outra vez o que já foi baixado.
