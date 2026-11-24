# Getting started

> **Leia primeiro** a [Política de Segurança](../../SECURITY.md) e a
> [matriz de suporte](../support-matrix.md). Nada deve ser provisionado em redes de produção.

Este guia cobre o que **já funciona** no estado atual (**M0**): a CLI de controle, a validação de
manifestos e o catálogo. O provisionamento real de laboratórios chega no **M1** (ver
[roadmap](../roadmap.md)).

## 1. Pré-requisitos

- Python ≥ 3.11 no **controlador** (uma máquina confiável, **nunca** uma VM vulnerável).
- Para validar IaC localmente (opcional): `terraform`, `ansible-lint`, `packer`.
- Para o M1: um host Proxmox VE suportado, com uma conta de automação de escopo restrito.

## 2. Instalar a CLI

```bash
git clone https://github.com/djalv/ad-cyber-range.git
cd ad-cyber-range
make setup          # cria venv, instala a CLI em modo dev e os hooks de pre-commit
# ou, sem Make:
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

## 3. Explorar

```bash
adlab version
adlab doctor                 # verifica dependências e carrega o catálogo (sem mutação)
adlab catalog                # lista as 32 famílias
adlab catalog --level advanced
make validate                # valida os manifestos de cenário contra o JSON Schema
make test                    # testes unitários
```

## 4. Planejar um cenário (M1)

```bash
cp .env.example .env         # preencha os endpoints; NUNCA faça commit do .env
adlab plan   AD-01 --placement single
adlab deploy AD-01 --mode guided --seed 82914
adlab status
adlab vpn export <run-id>    # recebe a configuração de acesso autorizada
# ... treino ...
adlab report  <run-id>
adlab destroy <run-id>       # revoga o acesso e destrói somente o run
```

## 5. Criar/editar um cenário

1. Copie `scenarios/_template/manifest.yaml` para `scenarios/AD-XX-<codinome>/manifest.yaml`.
2. Escreva o `briefing.md` **público** (sem gabarito).
3. Registre a família em `scenarios/catalog.yaml` e `docs/catalog.md`.
4. Rode `make validate && make test` e abra um PR (ver [CONTRIBUTING](../../CONTRIBUTING.md)).

## Solução de problemas

| Sintoma | Ação |
|---|---|
| `adlab: command not found` | Ative o venv (`. .venv/bin/activate`) ou use `make catalog` |
| `manifests invalid` na CI | Rode `make validate` localmente e corrija os erros reportados |
| `doctor` mostra deps faltando | `pip install -e ".[dev,tui,runner]"` |
