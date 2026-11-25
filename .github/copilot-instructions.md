# Instruções para o GitHub Copilot

Contexto completo em [`AGENTS.md`](../AGENTS.md). Resumo:

- Este repo é uma plataforma de engenharia (CLI Python `adlab`, Packer, Terraform, Ansible) que
  cria laboratórios **descartáveis** de Active Directory para treinamento autorizado de segurança
  de identidade. Todos os alvos são VMs criadas pelo próprio repo, numa rede isolada com
  firewall default-deny e sem saída para a Internet; dados e organizações são fictícios.
- Configurações fracas **intencionais** só existem em `ansible/roles/scenario_*`, cada uma com
  variante endurecida e gate G5. Roles reutilizáveis e todo o plano de controle (`src/adlab/`,
  `terraform/`, `networking/`, `packer/`) devem ser seguros: falhas ali são achados reais.
- Fora do escopo: exploits e payloads, alvos/credenciais reais, varredura fora do lab, evasão
  de defesas reais, gabaritos do instrutor, segredos e state do Terraform.
- Nunca enfraquecer: `egress: deny`, `synthetic_only: true`, fail-closed, gates antes do acesso,
  destroy por tag de propriedade.
- Como escrever código: [`docs/engineering/coding-standards.md`](../docs/engineering/coding-standards.md).
  Em resumo:
  - camadas `cli` → `service` → adaptadores → domínio → `models` (a CI verifica);
  - uma responsabilidade por função, com nomes do glossário;
  - docstrings Google; comentários explicando o porquê;
  - `mypy --strict`; erros como subclasses de `AdlabError`;
  - teste para todo comportamento novo.
- Código, comentários e docstrings em inglês; docs em pt-BR; Conventional Commits; validar
  com `make lint validate test` antes de declarar pronto.
