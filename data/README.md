# Источник данных — требуется решение автора

Home Credit Default Risk: https://www.kaggle.com/competitions/home-credit-default-risk/data
Правила конкурса: https://www.kaggle.com/competitions/home-credit-default-risk/rules. Данные предоставлены только для целей конкурса; не включены в этот архив.

Предложенный открытый источник: Yeh, I. (2009). Default of Credit Card Clients [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C55S3H. https://archive.ics.uci.edu/dataset/350/defaultofcreditcardclients. CC BY 4.0. 30 000 наблюдений, 23 признака; Тайвань, история апрель–сентябрь 2005; цель — неплатёж следующего месяца. Не данные банка Казахстана и не модель выдачи нового кредита. Доход/срок/новая сумма кредита отсутствуют. Валюта NTD. Обучение допускается только после согласия автора проекта.

После выбора UCI: `python ml/train.py --source uci-350 --download`. Скрипт сохранит исходник, очищенную таблицу, словарь, метрики, модель и графики. Демонстрационная финансовая анкета в KZT и исследовательские признаки в NTD разделены.
