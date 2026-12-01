# Machine Learning: дані та дослідження «Полиці»

Тут усе, що стосується даних і моделей: як отримано корпус текстів «Полиці», набір даних UA-LitEmo v2 і експерименти. Про сам застосунок див. `README.md` у корені репозиторію.

## Структура

| Папка | Що в ній |
|---|---|
| `Raw data/` | список творів (`ukrainian_literature.csv`) і скрипт, що завантажує тексти та нарізає фрагменти |
| `Preprocessing/` | очищення фрагментів (`Cleaning.py`) і звіт про відсіяні |
| `Annotation/` | перша розмітка корпусу моделлю `tabularisai/multilingual-emotion-classification` без донавчання |
| `Experiments/` | набір даних UA-LitEmo v2, порівняння моделей емоцій і методів підбору (етапи 1–3), результати |

## Як отримано корпус «Полиці»

```
Raw data/ukrainian_literature.csv                     41 твір, посилання на джерела
  -> Raw data/literature_extractor.py                 завантаження і нарізка фрагментів
  -> Preprocessing/fragments.jsonl                    544 фрагменти
  -> Preprocessing/Cleaning.py                        очищення: службові примітки, порожні, задовгі
  -> Preprocessing/clean_fragments.jsonl              540 фрагментів
  -> Annotation/analyze_dataset.py                 розмітка моделлю без донавчання
  -> Experiments/data/analyzed_fragments.jsonl
  -> Experiments/stage1_transformers_v3.py    переанотація найкращою донавченою моделлю
  -> Experiments/data/analyzed_fragments_tabularisai_ft_v3.jsonl   (цей файл імпортується в базу)
```

Команди:

```
cd "Machine Learning/Raw data"
python literature_extractor.py build ukrainian_literature.csv --out ../Preprocessing --min-words 300 --max-words 800
cd ../Preprocessing
python Cleaning.py
cd ../Annotation
pip install -r requirements.txt
python analyze_dataset.py
```

## Експерименти

Див. `Experiments/README.md`. Коротко:
- `Experiments/simple_models.ipynb` — усі етапи без трансформерів, збережений з результатами;
- `Experiments/polytsia_v3_colab.ipynb` — трансформери (Google Colab, GPU);
- `Experiments/run_pipeline.py` — усе з командного рядка.

## Музика

`Experiments/data/music_cc0_catalog.csv` — 36 записів з ліцензією CC0 1.0 з Internet Archive: J.S. Bach, «Goldberg Variations» у виконанні Kimiko Ishizaka; F. Chopin у записах Musopen. Каталог будує `Back-end/tools/music/make_catalog.py` (шлях від кореня репозиторію).
