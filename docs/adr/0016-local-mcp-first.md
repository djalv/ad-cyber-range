# ADR 0016 — MCP local como primeira integração

- **Status:** Aceito
- **Data:** 2026-11-23
- **Decisores:** Mantenedor da plataforma

## Contexto

Queremos integração com clientes de IA sem depender de um modelo específico nem manter um serviço público.

## Decisão

A primeira integração é um **servidor MCP local**, iniciado pelo cliente de IA por transporte stdio, reutilizando as interfaces de aplicação existentes. Plugin remoto fica para etapa posterior, sujeito a revisão de segurança e não condiciona a publicação self-hosted.

## Consequências

- (+) Sem servidor público; reutiliza a lógica da CLI.
- (−) Disponibilidade de servidores MCP depende do cliente; não presumir que todo estudante consiga instalar um plugin.
