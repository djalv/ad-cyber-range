# ADR 0007 — OPNsense dedicado on-premises

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

A fronteira de confiança exige um firewall que não dependa de regras alheias ao projeto e que seja a última barreira contra configuração interna incorreta.

## Decisão

On-premises, usar **OPNsense dedicado**, automatizado (coleção Ansible community; API homologada por versão). Na AWS, controles nativos (SGs/NACLs/rotas) com gateway dedicado quando necessário.

## Consequências

- (+) Namespace de objetos por instalação/run; política default-deny gerenciada.
- (−) Firewalls compartilhados exigem validação adicional; a implantação dedicada é o padrão mais simples e seguro.
