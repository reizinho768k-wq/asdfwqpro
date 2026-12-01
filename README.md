# JHX CHEATS — Painel Web (Python)

Versão **web** do sistema do app VPN JHX CHEATS, no estilo do **Hiddify Manager**:
login por key, sessão, config VLESS, subscription e QR — tudo em Python/Flask e pronto para GitHub.

Pasta: `C:\Users\erick\Downloads\JHX-WEB-PANEL`

## O que este site faz (e o que não faz)

**Faz:**
- Valida a key no **mesmo Firebase RTDB** do app (`vmteamnew-default-rtdb.firebaseio.com`, coleção `usuariosT`) — porta do `FirebaseLicenseManager.java`.
- Respeita status da licença, `device`/`dispositivos` (com "livre"), validade (`validade` em dias, `inicio`, `expiresAt`, datas ISO/dd-MM-yyyy) e manutenção.
- Mostra painel do usuário: registro, validade, tempo restante.
- Gera **link VLESS**, **URL de subscription** e **QR** para importar no Hiddify/v2rayNG.
- Expõe `/api/status` (JSON) para o app consultar.

**Não faz (limitação real):**
- Um site **não abre túnel VPN no navegador**. Navegador não pode criar `VpnService`.
- O túnel continua sendo feito pelo **app cliente** (libv2ray/VLESS). Este painel é o "user page" que entrega a config — exatamente o papel do painel do Hiddify.
- ESP/aim/magnet são recursos **dentro do app Android**; o site apenas informa o estado, não os controla.

## Rodar local

```bash
pip install -r requirements.txt
copy .env.example .env   # configure as variaveis
python app.py
```

Abra `http://localhost:5000`.

## Subir no GitHub / hospedar

1. Crie um repositório e envie esta pasta:
   ```bash
   git init
   git add .
   git commit -m "JHX Web Panel"
   git remote add origin https://github.com/SEU-USUARIO/jhx-web-panel.git
   git push -u origin main
   ```
2. O workflow em `.github/workflows/python-app.yml` instala deps e checa sintaxe a cada push.
3. hospede em **Render**, **Railway** ou **PythonAnywhere** com:
   - Build: `pip install -r requirements.txt`
   - Start: `gunicorn app:app --bind 0.0.0.0:$PORT`
   - Variáveis de ambiente: as do `.env.example`.

## Variáveis de ambiente

| Variável | O que é |
|---|---|
| `APP_NAME` | Nome exibido |
| `SECRET_KEY` | Chave das sessões (troque!) |
| `VLESS_SERVER_IP` | IP/domínio do servidor VLESS |
| `VLESS_PORT` | Porta (padrão 443) |
| `VLESS_UUID` | UUID do usuário VLESS |
| `VLESS_SNI` | SNI TLS |
| `VLESS_HOST` | Host do WebSocket |
| `VLESS_WS_PATH` | Path do WebSocket |
| `VLESS_NAME` | Nome do perfil |

> Os valores de VLESS ficam no **servidor**, nunca no código — por isso o `.env.example` está vazio.

## Rotas

- `/` — login
- `/web-login?key=XXXX` — login automático chamado pelo app VPN (abre o painel já autenticado)
- `/dashboard` — painel do usuário
- `/api/status` — JSON de estado da sessão
- `/sub/<token>` — subscription em base64 (token assinado, sem vazar a key)
- `/logout`

## Ligar o site ao app VPN

No `LoginActivity.java` do app VPN existe o botão **PAINEL WEB** (ao lado do GET KEY).
Ele abre:

```
https://jhx-web-panel.onrender.com?key=<key digitada>
```

Edite a constante `WEB_PANEL_URL` no `LoginActivity.java` com o endereço real do seu deploy.
O site recebe em `/web-login?key=...`, valida no Firebase e abre o dashboard já logado.

## Estudo do Hiddify

Analisei `Hiddify_5.9.15.apks`: app Flutter com `libhiddify-core.so` (core Go/sing-box),
que importa **subscription links**. O `Hiddify-Manager` (Python) é o painel server-side:
gerencia usuários limites e entrega configs. Este projeto segue esse mesmo modelo,
mas com o login e o formato VLESS do seu app.
