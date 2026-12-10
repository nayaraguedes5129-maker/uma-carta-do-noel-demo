# Uma Carta do Noel

Funil editável com página de venda, quiz em quatro etapas, abertura personalizada grátis, checkout, cartinha opcional e página de entrega com link individual. O modo padrão simula o pagamento e libera um MP4 e os PDFs sem cobrança.

## Abrir no computador

Com Docker instalado, extraia o ZIP, abra o terminal na pasta que contém o Dockerfile e rode:

```sh
docker build -t uma-carta-do-noel .
docker run --rm -p 127.0.0.1:8000:8000 -v noel-dados:/app/dados uma-carta-do-noel
```

Abra http://127.0.0.1:8000. Use um nome fictício, veja a prévia, escolha se quer a cartinha e clique em “Simular pagamento aprovado”. Guarde o link da entrega para abrir o mesmo pedido outra vez. Sem Docker, o projeto roda com Python 3.12, FFmpeg com libx264, fontes DejaVu, eSpeak NG para voz em português e as dependências de `requirements.txt`. Depois de instalá-las, rode `python servidor.py --preparar-trechos` e `python servidor.py`.

## Personalizar

| Onde | O que alterar |
| --- | --- |
| `oferta.json` | Marca, título, descrição e preços em centavos. O preço principal inicial é R$ 9,90 e a cartinha opcional custa R$ 3,90. |
| `index.html` | Cores no início do CSS, texto da página e perguntas do quiz. |
| `exemplo.mp4` | Vídeo de demonstração que aparece na página de venda. |
| `servidor.py` | Opções aceitas, roteiro da abertura, estilos dos PDFs, prazo de retenção e frases de cada cena. Atualize as opções aqui e no quiz juntos. |
| Pasta de clipes | Para mídia própria, configure `NOEL_CLIP_DIR` e inclua `presente-1.mp4` a `presente-5.mp4`, `conquista-1.mp4` a `conquista-4.mp4`, `incentivo-1.mp4` a `incentivo-3.mp4` e `final.mp4`. A ordem segue as listas no servidor. |

Os clipes ilustrados são produzidos no build com voz sintética pelo eSpeak NG. Para substituir os trechos por gravações próprias, use 540 × 960, 25 fps, H.264 em yuv420p e AAC mono a 48 kHz. A abertura personalizada é montada pela função `render_video`, com nome e narração produzidos no servidor. É ali que entra a gravação da carta ou uma voz licenciada. A prévia usa a abertura. O vídeo final concatena os demais trechos e é guardado para os próximos acessos.

## Hospedar e conectar o pagamento

O Dockerfile serve para hospedagem em um serviço que execute containers, como Railway. Configure um volume persistente em `/app/dados` e rode uma única instância do app. Os links ficam disponíveis por 30 dias. O primeiro acesso ao vídeo completo faz a renderização, e a entrega fica acessível pela URL individual.

O código inclui uma integração opcional com o checkout hospedado do Mercado Pago. Para ativar, configure `NOEL_PAGAMENTO=mercadopago`, `MP_ACCESS_TOKEN` com a credencial mantida no servidor e `NOEL_PUBLIC_URL` com a origem HTTPS publicada. O checkout oferece os métodos disponíveis na conta do Mercado Pago. O servidor libera a entrega após consultar a API e conferir referência, status aprovado, moeda e valor. A atualização do pagamento é feita pela página de entrega. Este pacote não configura uma conta, domínio, cobrança, webhook ou serviço de e-mail. Valide a volta do checkout e a aprovação de um pedido de teste em sua conta antes de abrir vendas. O link individual é disponibilizado na própria página.

Documentação do [Checkout Pro](https://www.mercadopago.com.br/developers/pt/reference/online-payments/checkout-pro-preferences/create-preference/post) e da [consulta do pagamento](https://www.mercadopago.com.br/developers/pt/reference/online-payments/checkout-pro-preferences/search-payments/get).

## Hotmart e envio por e-mail

O checkout Hotmart é aberto pelo botão de desbloqueio. O código aleatório do pedido vai no parâmetro `sck` e a Hotmart devolve o código no webhook. A cartinha é selecionada no checkout da Hotmart. O aplicativo usa o vínculo com a transação principal para liberar o adicional na mesma página de entrega.

Configure no servidor, por variáveis de ambiente:

| Variável | Valor |
| --- | --- |
| `NOEL_PAGAMENTO` | `hotmart` |
| `NOEL_PUBLIC_URL` | Origem HTTPS do servidor do funil |
| `NOEL_HOTMART_CHECKOUT` | Link `https://pay.hotmart.com/…` associado ao checkout personalizado |
| `NOEL_HOTMART_HOTTOK` | Token enviado pelo webhook da Hotmart |
| `NOEL_LINK_SECRET` | Segredo aleatório e persistente com pelo menos 32 caracteres |
| `NOEL_SMTP_HOST`, `NOEL_SMTP_PORT` | Servidor SMTP com TLS implícito, porta padrão 465 |
| `NOEL_SMTP_FROM`, `NOEL_SMTP_USER`, `NOEL_SMTP_PASSWORD` | Remetente verificado e autenticação SMTP |
| `NOEL_RESEND_API_KEY`, `NOEL_RESEND_FROM` | Alternativa HTTPS ao SMTP. Use a chave de envio e um endereço de domínio verificado no Resend. Necessária nos planos Railway que bloqueiam SMTP. |

Cadastre o webhook v2 em `/api/hotmart` para os produtos 9206934 e 9207042, com os eventos de compra aprovada, reembolso, chargeback e cancelamento. Os segredos ficam no servidor. Valide em ambiente de teste se o `sck` é devolvido após a aprovação, se o e-mail chega e se a cartinha aparece apenas após aprovação do adicional. Use o mesmo volume persistente e o mesmo segredo de entrega nas atualizações.
