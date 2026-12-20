# Muse · Локальная студия

## Запуск

В каталоге ui выполните `npm ci` и `npm run build` с Node 22.12+.
В корне проекта выполните `pip install -r requirements.txt` и `uvicorn server:app --host 127.0.0.1 --port 3030`. Откройте http://127.0.0.1:3030.
Отдельный HTML подходит для просмотра макета. Для генерации требуется FastAPI.

Перед запуском задайте RUNPOD_API_KEY в окружении серверного процесса через хранилище секретов. Не добавляйте его в код, клиент или Git. Без ключа создание задания заблокировано. Сервер использует RUNPOD_IMAGE_ENDPOINT_ID с исходным значением iuxs4jl8r4sma3.

## Отправка

Один клик по «Сгенерировать» отправляет один платный POST /runsync. Сайт резервирует идентификатор формы до отправки и отклоняет повтор с тем же идентификатором. Повторное открытие формы создаёт новый идентификатор. Автоматического повтора, смены формата или опроса нет. Если RunPod вернул IN_QUEUE или IN_PROGRESS, в «Моих кадрах» доступна кнопка «Проверить статус» для GET /status/{id}. При тайм-ауте проверьте историю заданий RunPod до новой отправки. При 403 проверьте команду, доступ ключа к endpoint и разрешение на запуск. Сетевой тайм-аут POST составляет 120 секунд.

Поддерживаются ответы COMPLETED с одной картинкой в Base64, в том числе output.images[0].data и output.image. Ссылки на внешние хранилища сервер не скачивает. Исходная картинка преобразуется в JPEG без метаданных. Галерея показывает только одобренные неприватные снимки. Портреты закрыты. Для локальной проверки оператор может после просмотра выставить approved=1 для конкретного id в jobs. Локальная SQLite и анонимная cookie на 30 дней. Потеря cookie лишает доступа к личным работам. Не выставляйте этот сервер в интернет без авторизации, лимитов расходов и модерации.

## Два контракта

- RUNPOD_INPUT_MODE=prompt оставлен для других обработчиков. Запрос из example-prompt.json на текущем endpoint вернул ошибку Missing 'workflow' parameter.
- RUNPOD_INPUT_MODE=workflow по умолчанию. Сервер отправляет input.workflow, имя остаётся в Muse. В workflow.json сохранён оригинал Z-Image Turbo с исправленным экранированием ключей _meta. В example-workflow.json показана подготовленная версия на 512×720 с batch_size=1. Сервер прикладывает pose.png в input.images как Base64. Узел 67 загружает портрет для DWPreprocessor и ControlNet. Источник позы — [Unsplash](https://images.unsplash.com/photo-1534528741775-53994a69daeb), кадрирование 512×720. Граф требует модели и расширения из исходного графа. Вариант для отправки обходит узел 88 без заданной замены, соединяя 80 с 45 напрямую. Узлы 44 и 90 получают новые seed. Проверено на RunPod с приложенной позой и настройками из example-workflow.json. Получен один PNG 512×720.

В presets.py заданы поля [Female Person](https://github.com/euan-gwd/comfyui-character-prompt-builder/blob/a8b39d61522839497fc092ad91f1560b9639dcae/node_defs/female_person.py) и [Scene](https://github.com/euan-gwd/comfyui-character-prompt-builder/blob/a8b39d61522839497fc092ad91f1560b9639dcae/node_defs/scene.py) по схеме версии 2.4.1. Списки значений взяты из [character_prompt.json](https://github.com/euan-gwd/comfyui-character-prompt-builder/blob/a8b39d61522839497fc092ad91f1560b9639dcae/resources/character_prompt.json). Сохранение внешности ограничено параметрами, точное совпадение лица не гарантируется. Место задаётся для кадра. Остальные демофотографии Unsplash используются только для макета.

## Локальные проверки без запросов к RunPod

- `python runpod_client.py` и `python runpod_client.py --prompt` печатают примеры.
- `python -m unittest -v` проверяет контракт, защиту повторов и видимость.
- В ui после сборки выполните `npm test` и `python test_flow.py`. Требуются Python Playwright и Chromium по пути /usr/bin/chromium. Тесты подменяют транспорт.
