# Bandeira Tarifária ANEEL para Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Validar](https://github.com/kevind3v/ha-bandeira-tarifaria-aneel/actions/workflows/validate.yaml/badge.svg)](https://github.com/kevind3v/ha-bandeira-tarifaria-aneel/actions/workflows/validate.yaml)

Integração para o Home Assistant que mostra a **bandeira tarifária vigente** (Verde, Amarela, Vermelha P1, Vermelha P2) e o **valor adicional por kWh**, usando os [dados abertos da ANEEL](https://dadosabertos.aneel.gov.br/dataset/bandeiras-tarifarias).

> **Integração não oficial.** Este projeto não tem vínculo com a ANEEL. Ele apenas lê os dados públicos que a agência publica.

## Instalação

### HACS (recomendado)

1. No HACS, abra o menu ⋮ → **Repositórios personalizados**.
2. Adicione `https://github.com/kevind3v/ha-bandeira-tarifaria-aneel` com a categoria **Integração**.
3. Procure **Bandeira Tarifária ANEEL**, instale e reinicie o Home Assistant.

### Manual

Copie a pasta `custom_components/bandeira_tarifaria_aneel` para o `custom_components` do seu Home Assistant e reinicie.

## Configuração

**Configurações → Dispositivos e serviços → Adicionar integração → Bandeira Tarifária ANEEL.**

Escolha de quanto em quanto tempo consultar a ANEEL (1 a 24 horas, padrão 12 h). Dá para mudar depois em **Configurar**, sem reinstalar.

## Entidades

| Entidade | Exemplo | Descrição |
|---|---|---|
| `sensor.bandeira_tarifaria_aneel` | `Vermelha P1` | Bandeira vigente (sensor do tipo enum) |
| Competência | `2026-11` | Mês a que a bandeira se refere |
| Adicional | `0.04463 BRL/kWh` | Valor que a bandeira soma por kWh (0 na verde) |
| Consulta ANEEL | ligado/desligado | Diagnóstico: se a última consulta deu certo |
| Atualizar agora | botão | Força uma consulta na hora |

Os estados do sensor principal são `verde`, `amarela`, `vermelha_p1`, `vermelha_p2` e `escassez_hidrica`. A interface mostra os nomes traduzidos.

**Atributos do sensor principal:** `bandeira_nome`, `competencia`, `adicional_kwh`, `cor` (hex, útil em cards), `bandeira_anterior`, `competencia_anterior`, `atualizado_aneel`.

Se a ANEEL ficar fora do ar, os sensores mantêm o último valor por até 72 horas antes de ficarem indisponíveis.

> A ANEEL publica a bandeira de cada mês com algum atraso. Use o atributo `competencia` para saber a que mês o valor se refere.

## Evento de mudança

Quando a ANEEL publica um mês novo com uma bandeira diferente da anterior, a integração dispara o evento `bandeira_tarifaria_aneel_alterada`:

```yaml
triggers:
  - trigger: event
    event_type: bandeira_tarifaria_aneel_alterada
actions:
  - action: notify.notify
    data:
      message: >
        Bandeira mudou de {{ trigger.event.data.bandeira_anterior }}
        para {{ trigger.event.data.bandeira_nome }}
        (+R$ {{ trigger.event.data.adicional_kwh }}/kWh).
```

Dados do evento: `bandeira`, `bandeira_nome`, `competencia`, `adicional_kwh`, `adicional_mwh`, `atualizado_aneel`, `bandeira_anterior` e `competencia_anterior`.

## Fonte dos dados

[Bandeiras Tarifárias — Dados Abertos ANEEL](https://dadosabertos.aneel.gov.br/dataset/bandeiras-tarifarias) (recurso `0591b8f6-fe54-437b-b72b-1aa2efd46e42`).

---

### English

Unofficial Home Assistant integration that shows the current Brazilian electricity tariff flag and its additional charge per kWh, using ANEEL open data. Install via HACS as a custom repository, then add it from Settings → Devices & services. Not affiliated with ANEEL.

## Licença

[MIT](LICENSE)
