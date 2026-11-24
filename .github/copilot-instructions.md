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
- Código em inglês (Python ≥ 3.11, ruff 100 colunas, Pydantic); docs em pt-BR; Conventional
  Commits; validar com `make lint validate test`.
