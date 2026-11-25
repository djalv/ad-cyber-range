## O que muda

<!-- Descrição curta e objetiva. Link para a issue: Closes #___ -->

## Tipo

- [ ] feat  - [ ] fix  - [ ] docs  - [ ] refactor  - [ ] test  - [ ] chore  - [ ] ci

## Checklist

- [ ] `make lint` passa (ruff, mypy --strict, contratos de arquitetura, yamllint, ansible-lint)
- [ ] `make validate` passa (manifestos válidos)
- [ ] `make test` passa (cobertura ≥ 90%)
- [ ] Segue [`docs/engineering/coding-standards.md`](../docs/engineering/coding-standards.md): uma responsabilidade por função, nomes do glossário, docstrings Google, comentários com o porquê
- [ ] Testes novos cobrem o comportamento novo; nenhum teste foi enfraquecido
- [ ] Nenhuma regra foi suspensa sem justificativa na mesma linha
- [ ] Atualizei docs/ADR quando a decisão de arquitetura mudou
- [ ] Atualizei o `CHANGELOG.md` (seção Unreleased)

## Revisão de segurança / isolamento

- [ ] A mudança **preserva** os gates de contenção (G2a–G2f) ou não os afeta
- [ ] Não adiciona segredos, state, perfis de VPN emitidos ou evidências ao repositório
- [ ] Para cenários: as invariantes da família continuam válidas e o briefing permanece sanitizado

## Como foi verificado

<!-- Comandos executados e saída relevante -->
