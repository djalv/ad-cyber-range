# OPNsense reference policy (ACTIVE state)

| Origem → destino | Política |
|---|---|
| Aluno VPN → redes do run | Permitir somente CIDRs e serviços previstos no escopo |
| Run → aluno VPN / LAN pessoal | Negar novas conexões; permitir apenas retorno stateful |
| Run → Internet / outros runs / gestão | **Negar** por padrão, inclusive IPv6 |
| Run → DNS/NTP internos | Permitir apenas resolvedores/fontes aprovados |
| Controle → run | Negar/limitar ao fluxo estritamente necessário após bootstrap |
| Run → coletor externo | Somente ingestão autenticada; sem console reverso |

**Kill switch**: interrupção do controlador ou do túnel mantém o bloqueio. Reabertura exige
novo gate G2. Veja `../../docs/acceptance-gates.md`.
