# Centro de Apoio para API: Leitura de Placas (LPR)

Integrando a tecnologia de leitura de placas veiculares.

Guia de referência para integração de eventos LPR via função Push, escrito pelo autor a partir da documentação recebida do suporte de integração da Intelbras (modelo VIP-7260-LPR-IA-FT-G2) e adaptado ao fluxo deste projeto. O documento original não é redistribuído aqui, e a Intelbras não tem relação com este projeto.

---

## Como funciona a função Push em câmeras LPR

A função **Push** permite que a própria câmera LPR envie proativamente os eventos capturados (leitura de placas, estado do dispositivo ou sinal de keep-alive) para um servidor remoto definido pela aplicação integradora.

Esse envio ocorre via protocolo **HTTP**, em formato **JSON**, e utiliza o modelo de autenticação **HTTP Digest**.

A arquitetura é baseada em dois modos principais:

- **Webhook** (100% ativo): a câmera envia `POST` no endpoint configurado.
- **Subscribe** (túnel persistente): a aplicação abre a conexão e recebe eventos no mesmo canal.

> **Nota técnica:** o modelo VIP 7250 LPR IA FT de primeira geração não possui a função Push.

---

## Modo Webhook (função Push ativa)

Neste modo, a câmera LPR é totalmente ativa: ela detecta eventos (como uma placa lida) e envia imediatamente um `POST` para o endereço configurado do servidor da aplicação.

### Características

- A aplicação é 100% passiva (apenas recebe).
- A câmera inicia a requisição HTTP.
- Espera-se resposta `HTTP 200` com payload válido.
- Em caso de erro, o evento é reenviado automaticamente.

### Requisitos

- O webhook deve estar disponível na internet.
- Deve responder corretamente (status `200`).
- Deve validar e registrar os eventos recebidos.

### Endpoints obrigatórios

```js
router.post("/NotificationInfo/DeviceInfo")
// Recebe informações do dispositivo (como status ou atualizações)
// Resposta esperada:
res.status(200).json({ Result: true, Message: "Success" });

router.post("/NotificationInfo/KeepAlive")
// Keep-alive enviado periodicamente caso não haja eventos
// Resposta esperada:
res.status(200).send({});

router.post("/NotificationInfo/TollgateInfo")
// Evento de leitura de placa veicular
// Payload inclui dados como timestamp, imagem e número da placa
```

> **Atenção — inconsistência na documentação oficial:** os exemplos de rota usam o prefixo `/NotificationInfo/...`, enquanto as tabelas do glossário registram `/Notification/KeepAlive` e `/Notification/TollgateInfo` (sem o sufixo `Info`). Na prática o firmware envia para `/NotificationInfo/...`; recomenda-se registrar **ambos os prefixos** no servidor para evitar `404`.

---

## Modo Subscribe (conexão persistente HTTP)

Neste modelo, a aplicação assume um papel ativo inicial, estabelecendo uma conexão com a câmera que permanece aberta para troca contínua de dados.

### Etapas do fluxo

1. A aplicação envia um pedido de conexão para a câmera LPR.
2. A câmera autentica e aceita a requisição.
3. A câmera passa a enviar eventos no mesmo canal HTTP aberto.

### Observações importantes

- A conexão não pode ser encerrada; se cair, a aplicação deve refazê-la.
- Este modelo simula um túnel HTTP entre cliente e servidor.
- Postman, Insomnia ou Thunder Client **não funcionam** nesse modo.
- Para o escopo deste projeto, o modo recomendado é **Webhook**.

---

## Autenticação HTTP Digest (para ambos os modos)

As câmeras que utilizam Push autenticam a aplicação por meio de HTTP Digest. O processo segue:

1. A câmera envia um desafio (`401 Unauthorized` com `nonce` e `realm`).
2. A aplicação responde com o cabeçalho `Authorization: Digest ...`.

### Exemplo de desafio da câmera

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Digest realm="DH_00408CA5EA04",
nonce="000562fdY631973ef04f77a3ede7c1832ff48720ef95ad",
stale=FALSE,
qop="auth"
```

### Exemplo de cabeçalho de resposta

```http
Authorization: Digest username="admin", realm="DH_00408CA5EA04",
nc=00000001, cnonce="0a4f113b", qop="auth",
nonce="000562fdY631973ef04f77a3ede7c1832ff48720ef95ad", uri="/cgi-bin/magicBox.cgi?action=getLanguageCaps",
response="65002de02df697e946b750590b44f8bf"
```

---

## Glossário de respostas

### 1) Envio de informações básicas (`DeviceInfo`)

| Campo | Descrição |
| --- | --- |
| URI | `/NotificationInfo/DeviceInfo` |
| Método | `POST` |
| Request Parameters | None |
| Descrição | Envia as informações básicas do equipamento para o servidor. Após o primeiro envio ser concluído com sucesso, o dispositivo deve reenviar os dados sempre que ocorrer qualquer atualização nessas informações. |

#### Definição das informações básicas do dispositivo

| Amostra | Descrição | Obrigatório | Value |
| --- | --- | --- | --- |
| `"DeviceName": "VIP-7250-LPR-IA-FT-G2"` | Nome do dispositivo | SIM | |
| `"DeviceModel": "VIP-7250-LPR-IA-FT-G2"` | Modelo do dispositivo | Não | |
| `"DeviceType": "Tolgate"` | Tipo do dispositivo | Não | `"Tolgate"`: ANPR / `"E-Police"`: electric alarm equipment |
| `"Manufacturer": "Intelbras"` | Fabricante | Não | |
| `"IPAdress": "192.168.1.108"` | Endereço IPv4 | Não | |
| `"IPV6Address": "::"` | Endereço IPv6 | Não | |
| `"MACAdress": "A:B:C"` | Endereço MAC | Não | |
| `"DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc"` | Identificação única | SIM | UUID |

#### Exemplo de payload

```json
{
  "DeviceName": "VIP-7250-LPR-IA-FT-G2",
  "DeviceModel": "VIP-7250-LPR-IA-FT-G2",
  "DeviceType": "Tolgate",
  "Manufacturer": "Intelbras",
  "IPAdress": "192.168.1.108",
  "IPV6Address": "::",
  "MACAdress": "A:B:C",
  "DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc"
}
```

#### Definição da resposta

| Amostra | Descrição | Obrigatório | Value |
| --- | --- | --- | --- |
| `"Result": true` | Resultado | SIM | `true`: success / `false`: failed |
| `"Message": "Success"` | Mensagem | Não | |

```json
{ "Result": true, "Message": "Success" }
```

---

### 2) Mensagem de Heartbeat (`KeepAlive`)

| Campo | Descrição |
| --- | --- |
| URI | `/NotificationInfo/KeepAlive` (glossário oficial: `/Notification/KeepAlive`) |
| Método | `POST` |
| Request Parameters | None |
| Descrição | Recurso da aplicação para verificar regularmente o status do dispositivo conectado. |

O Heartbeat é utilizado pela plataforma para identificar o status do dispositivo. Se ele não for recebido dentro de **3 ciclos** (valor recomendado), sendo cada ciclo de **5 minutos** (valor recomendado), a plataforma poderá gerar um alarme para verificar o status de funcionamento do dispositivo.

#### Definição da mensagem de Heartbeat

| Amostra | Descrição | Obrigatório | Value |
| --- | --- | --- | --- |
| `"Active": true` | Resultado do Heartbeat | SIM | `true`: indica sucesso ao retornar o Heartbeat |
| `"DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc"` | Consistente com a informação retornada pelo dispositivo | Não | UUID |

```json
{ "Active": true, "DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc" }
```

#### Resposta esperada

```json
{}
```

---

### 3) Snapshots e dados do evento de leitura de placas (`TollgateInfo`)

| Campo | Descrição |
| --- | --- |
| URI | `/NotificationInfo/TollgateInfo` (glossário oficial: `/Notification/TollgateInfo`) |
| Método | `POST` |
| Request Parameters | None |
| Descrição | Enviar os dados e a imagem do snapshot ANPR, podendo incluir a imagem original e a imagem destacando a placa do veículo. |

#### Definição do payload

**`Picture` — informações da imagem**

| Amostra | Descrição | Obrigatório | Value |
| --- | --- | --- | --- |
| `"NormalPic": { "PicName": "xyz.jpg", "Content": "" }` | Imagem original | Não | `Content` codificado em Base64 |
| `"CutoutPic": { "PicName": "zyx.jpg", "Content": "" }` | Recorte da placa veicular | Não | `Content` codificado em Base64 |
| `"VehiclePic": { "PicName": "zyx.jpg", "Content": "" }` | Imagem completa do veículo | Não | `Content` codificado em Base64 |
| `"FacePic": [{ "PicType": 1, "PicName": "zyx.jpg", "Content": "" }]` | Imagem da face | Não | Array. `PicType`: int(32), face picture type |

**`Plate` — informações da placa**

| Amostra | Descrição | Obrigatório | Value |
| --- | --- | --- | --- |
| `"IsExist": true` | Existência de uma placa cadastrada | SIM | Bool |
| `"PlateNumber": "ABC1234"` | Caracteres da placa | Não | char(64). Suporta múltiplos métodos de codificação: UTF-8, GB2312, ASCII hexadecimal |
| `"ADR": "ABC1234"` | Informações do veículo (caminhão de carga com identificação de componente químico) | Não | char(32). Somente quando o componente químico carrega a placa com identificador visível |
| `"PlateColor": "Gray"` | Cor da placa | SIM | |
| `"PlateType": "Normal"` | Tipo da placa veicular | SIM | |
| `"Confidence": 80` | Confiabilidade | Não | Range de confiabilidade **0 – 255** |
| `"BoundingBox": [10, 20, 30, 40]` | Coordenadas da placa veicular | SIM | left, up, right, down |
| `"UploadNum": ""` | Upload do número de série | Não | int(32). Imagem auto-adicionada com número de série: 0, 1, 2… |
| `"Channel": 0` | Canal | Não | int(32). Há apenas um canal, e o número do canal é 0. O canal de número 0 corresponde ao canal 1, o 1 ao canal 2, e assim por diante |

**`Vehicle` — informações do veículo**

| Amostra | Descrição | Obrigatório | Value |
| --- | --- | --- | --- |
| `"VehicleColor": "White"` | Cor do veículo | Não | |
| `"VehicleSign": "Audi"` | Logo/marca do veículo | Não | |
| `"VehicleType": "PassengerCar"` | Tipo do veículo | Não | |
| `"VehicleSeries": "UnKnown"` | Geração do veículo | Não | Temporariamente não identificado |
| `"Speed": 0` | Velocidade | Não | Unidade: km/h |

**`SnapInfo` — informações da captura**

| Amostra | Descrição | Obrigatório | Value |
| --- | --- | --- | --- |
| `"TriggerSource": "Coil"` | Fonte do evento | Não | `"Unknown"`, `"Coil"`, `"Radar"`, `"Video"` |
| `"SnapTime": "2018-03-01 16:00:00"` | Horário da captura | Não | `yyyy-mm-dd hh:mm:ss` |
| `"AccurateTime": "2020-08-29 13:38:23.246"` | Momento exato do evento | Não | `yyyy-mm-dd hh:mm:ss.sss` |
| `"SnapAddress": ""` | Endereço de captura | Não | char(64) |
| `"LanNo": 1` | Número da pista | Não | int(32). A numeração começa em 1 |
| `"Direction": "Obverse"` | Sentido da captura | Não | `"Obverse"`: frontal / `"Reverse"`: traseiro |
| `"OpenStrobe": true` | Abrir acesso | Não | Bool. `true`: abre o acesso / `false`: não abre |
| `"AllowUser": true` | Está na lista de permitidos | Não | Bool |
| `"AllowUserEndTime": "2019-11-29 23:59:59"` | Validade na lista de permitidos | Não | `yyyy-mm-dd hh:mm:ss` |
| `"BlockUser": true` | Está na lista de bloqueados | Não | Bool |
| `"BlockUserEndTime": "2019-11-29 23:59:59"` | Validade na lista de bloqueados | Não | `yyyy-mm-dd hh:mm:ss` |
| `"DefenseCode": "xxxx"` | Código de antifalsificação | SIM | |
| `"DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc"` | Código único de identificação por dispositivo | SIM | UUID |

#### Exemplo reduzido de payload

```json
{
  "Picture": {
    "Plate": {
      "IsExist": true,
      "PlateNumber": "ABC1234",
      "PlateColor": "Gray",
      "PlateType": "Normal",
      "Confidence": 80,
      "BoundingBox": [10, 20, 30, 40],
      "Channel": 0
    },
    "Vehicle": {
      "VehicleColor": "White",
      "VehicleSign": "Audi",
      "VehicleType": "PassengerCar",
      "Speed": 0
    },
    "SnapInfo": {
      "TriggerSource": "Coil",
      "SnapTime": "2026-02-10 09:30:45",
      "AccurateTime": "2026-02-10 09:30:45.246",
      "LanNo": 1,
      "Direction": "Obverse",
      "OpenStrobe": true,
      "DefenseCode": "xxxx",
      "DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc"
    }
  }
}
```

#### Definição da resposta de retorno do ANPR no ponto de acesso

| Amostra | Descrição | Obrigatório | Value |
| --- | --- | --- | --- |
| `"Result": true` | Resultado | SIM | `true`: processado com sucesso / `false`: processamento falhou |
| `"DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc"` | Código único de identificação por dispositivo | SIM | UUID |
| `"PlateNumber": "ABC1234"` | Dados da leitura de placa recebidos com sucesso | Não | char(32), string com os caracteres da placa |
| `"AllowUser": true` | Se a placa estiver cadastrada na lista de permitidos | Não | `true`: allowlist / `false`: não está na allowlist. Se o cenário não exigir essa função, omita o campo ou use o padrão `true` |
| `"BlockUser": true` | Se a placa estiver cadastrada na lista de bloqueados | Não | `true`: blocklist / `false`: não está na blocklist. Se o cenário não exigir essa função, omita o campo ou use o padrão `true` |
| `"OpenStrobe": true` | Abrir ou não o acesso | Não | `true`: o portão precisa ser aberto / `false`: o portão não será aberto. Se o cenário não exigir essa função, omita o campo |

```json
{
  "Result": true,
  "DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc",
  "PlateNumber": "ABC1234",
  "AllowUser": true,
  "BlockUser": false,
  "OpenStrobe": true
}
```

---

## Referência de implementação

Exemplo funcional de um servidor webhook para o recebimento de eventos dos dispositivos LPR com a tecnologia Push:

- GitHub — `Samuel-Souza-Paiva/Lpr-Push`: Webhook server for LPR push function.

---

## Regras aplicadas neste projeto

> Esta seção descreve decisões próprias da aplicação e **não** faz parte da documentação oficial.

### Endpoints implementados

Os dois prefixos citados na documentação oficial (`/NotificationInfo/...` dos exemplos de código e `/Notification/...` das tabelas de glossário) são aceitos para os três endpoints, para não arriscar um `404` conforme o firmware da câmera:

- `POST /NotificationInfo/TollgateInfo` e `POST /Notification/TollgateInfo` (endpoint principal)
- `POST /NotificationInfo/KeepAlive` e `POST /Notification/KeepAlive`
- `POST /NotificationInfo/DeviceInfo` e `POST /Notification/DeviceInfo`

### Comportamento

- Persistência na tabela `plate_readings`, exclusivamente em PostgreSQL (sem fallback local).
- Deduplicação de leitura por placa em janela curta (30s).
- Capturas Base64 salvas em `src/lpr_webhook/static/captures` quando presentes.

### Conformidade com o contrato oficial de resposta

O `TollgateInfo` responde com o objeto **plano** definido na documentação oficial:

```json
{"Result": true, "DeviceID": "1c11c9c4-8dbc-4391-0dd7-56764ba18dbc", "PlateNumber": "ABC1234"}
```

Os campos opcionais `AllowUser`, `BlockUser` e `OpenStrobe` são omitidos porque este projeto não controla catracas/portões — a própria documentação recomenda omitir o campo quando a função não é usada. O `KeepAlive` responde `{}` e o `DeviceInfo` responde `{"Result": true, "Message": "Success"}`, ambos também alinhados ao contrato oficial.

---

## Considerações finais

- Utilize o modo **Webhook** para cenários simples e robustos, onde a aplicação apenas escuta.
- Utilize o modo **Subscribe** se for necessário manter uma conexão em tempo real, contínua.
- Sempre implemente e valide os endpoints obrigatórios.
- Garanta disponibilidade pública da aplicação receptora.
- Teste exaustivamente em ambiente controlado.
- Use este documento em conjunto com o manual técnico oficial Intelbras para detalhes de campos avançados.
