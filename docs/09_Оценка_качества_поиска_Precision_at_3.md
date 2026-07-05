# 09. Оценка качества поиска: Precision@3

Метрика **Precision@3** показывает, попадает ли ожидаемый документ в топ-3 выдачи
для набора эталонных запросов.

## Методика

1. Запустите систему: `docker compose up --build`.
2. Загрузите набор тестовых документов: `./init.sh` (в Windows / Git Bash /
   WSL — `bash init.sh`) или вручную через интерфейс. Зафиксируйте состав
   загруженных файлов.
3. Сформируйте эталонный набор из 10 запросов; для каждого заранее известен
   ожидаемый документ-источник.
4. Для каждого запроса выполните поиск (`GET /api/v1/search?q=...` или через
   интерфейс) и запишите имена файлов из топ-3 результатов.
5. Отметьте, входит ли ожидаемый документ в топ-3: `1` — да, `0` — нет.
6. Precision@3 по строке равна значению из шага 5.
7. Итоговая оценка — среднее по всем 10 запросам.

## Состав корпуса при прогоне

Прогон выполнен на 10 открытых PDF, загруженных скриптом `init.sh` от имени
тестового пользователя (порядок загрузки детерминирован массивом `URLS` в
скрипте). Имена файлов формируются как `document_1.pdf … document_10.pdf`;
содержимое каждого известно, что позволяет обосновать ожидаемый документ по
теме статьи:

| Файл | Содержимое (открытая статья) |
| --- | --- |
| `document_1.pdf` | Attention Is All You Need (Transformer) |
| `document_2.pdf` | BERT: Pre-training of Deep Bidirectional Transformers |
| `document_3.pdf` | Deep Residual Learning for Image Recognition (ResNet) |
| `document_4.pdf` | Generative Adversarial Nets (GAN) |
| `document_5.pdf` | Very Deep Convolutional Networks (VGG) |
| `document_6.pdf` | Batch Normalization |
| `document_7.pdf` | Adam: A Method for Stochastic Optimization |
| `document_8.pdf` | Rich Feature Hierarchies for Object Detection (R-CNN) |
| `document_9.pdf` | U-Net: Convolutional Networks for Biomedical Image Segmentation |
| `document_10.pdf` | Efficient Estimation of Word Representations (word2vec) |

## Таблица результатов

Значения получены реальным прогоном 10 запросов (`GET /api/v1/search?q=…&limit=3`)
от имени тестового пользователя на поднятом стеке. В колонке «Документы в топ-3»
перечислены имена файлов из карточек результатов в порядке ранжирования.

| № | Поисковый запрос | Ожидаемый документ | Документы в топ-3 | Найден в топ-3 (1/0) |
| --- | --- | --- | --- | --- |
| 1 | attention is all you need | `document_1.pdf` | `document_1.pdf`, `document_2.pdf`, `document_2.pdf` | 1 |
| 2 | BERT bidirectional transformers language understanding | `document_2.pdf` | `document_2.pdf`, `document_2.pdf`, `document_2.pdf` | 1 |
| 3 | deep residual learning image recognition | `document_3.pdf` | `document_3.pdf`, `document_3.pdf`, `document_1.pdf` | 1 |
| 4 | generative adversarial networks | `document_4.pdf` | `document_4.pdf`, `document_4.pdf`, `document_4.pdf` | 1 |
| 5 | very deep convolutional networks large-scale image | `document_5.pdf` | `document_5.pdf`, `document_9.pdf`, `document_5.pdf` | 1 |
| 6 | batch normalization internal covariate shift | `document_6.pdf` | `document_6.pdf`, `document_6.pdf`, `document_6.pdf` | 1 |
| 7 | Adam method stochastic optimization | `document_7.pdf` | `document_7.pdf`, `document_6.pdf`, `document_7.pdf` | 1 |
| 8 | rich feature hierarchies object detection segmentation | `document_8.pdf` | `document_8.pdf`, `document_9.pdf`, `document_8.pdf` | 1 |
| 9 | U-Net convolutional networks biomedical image segmentation | `document_9.pdf` | `document_9.pdf`, `document_9.pdf`, `document_9.pdf` | 1 |
| 10 | efficient estimation word representations vector space | `document_10.pdf` | `document_10.pdf`, `document_10.pdf`, `document_10.pdf` | 1 |

**Precision@3 (итог):** 10 / 10 = **1.00**. Во всех десяти запросах ожидаемый
документ не только попал в топ-3, но и занял первую позицию выдачи.

## Замечания к интерпретации

- Результаты зависят от состава корпуса и формулировок запросов; фиксируйте и то,
  и другое, чтобы прогон был воспроизводим.
- Русскоязычный анализатор `analysis-ru` учитывает морфологию, поэтому разные
  словоформы одного термина считаются совпадениями.
- Единица выдачи — чанк, а не файл; в топ-3 берётся имя файла из карточки
  результата.

> Статус: методика и данные собраны реальным прогоном на поднятом стеке
> (10 запросов, корпус из 10 открытых PDF, Precision@3 = 1.00). Результат
> воспроизводим при том же составе корпуса и формулировках запросов.
