ASTRA CLIENT 0.4 — Windows 10/11
================================

Это проект собственного лаунчера ASTRA CLIENT. Он запускает Minecraft напрямую,
не открывая официальный Minecraft Launcher. Для игры требуется действительная
покупка Minecraft: Java Edition на Microsoft-аккаунте.

ВАЖНО
-----
В проекте НЕТ обхода лицензии, взломанной авторизации или поддельных токенов.
Вход проверяется через Microsoft, Xbox и Minecraft Services. Аккаунты без
профиля Minecraft Java Edition не смогут запустить игру. Офлайн-режим без
лицензии намеренно не реализован.

ФУНКЦИИ
-------
- Собственное окно ASTRA CLIENT, чёрно-фиолетовый дизайн.
- Прямой запуск игры без открытия официального лаунчера.
- Microsoft Device Code вход.
- Проверка наличия Minecraft Java Edition на аккаунте.
- Автоматическая установка Minecraft и Fabric.
- Профили 1.16.5 и 1.21.4.
- Windows 10/11, сборка одного ASTRA CLIENT.exe.

ПЕРВАЯ НАСТРОЙКА MICROSOFT ВХОДА
--------------------------------
Для Microsoft OAuth нужен Client ID приложения. Это ограничение Microsoft:
лаунчер не может безопасно использовать чужой Client ID.

1. Открой https://portal.azure.com/
2. Перейди в Microsoft Entra ID -> App registrations -> New registration.
3. Название: ASTRA CLIENT.
4. Supported account types: Personal Microsoft accounts only
   (или accounts in any organizational directory and personal Microsoft accounts).
5. Redirect URI можно оставить пустым.
6. Нажми Register и скопируй Application (client) ID.
7. В Authentication включи Allow public client flows = Yes.
8. В API permissions добавь делегированные разрешения XboxLive.signin
   и offline_access, если портал позволяет выбрать Xbox Live.
   Если XboxLive.signin недоступно в твоём каталоге, используй приложение/
   конфигурацию, поддерживающую Xbox Live OAuth; без этого Microsoft/Xbox
   авторизация не завершится.

Перед запуском задай переменную окружения:
  ASTRA_MICROSOFT_CLIENT_ID = твой Application (client) ID

Для локального запуска:
  py -m pip install -r requirements.txt
  set ASTRA_MICROSOFT_CLIENT_ID=ТВОЙ_CLIENT_ID
  py ASTRA_CLIENT.py

СБОРКА ОДНОГО EXE ЧЕРЕЗ GITHUB ACTIONS
--------------------------------------
1. Создай GitHub-репозиторий и загрузи в него все файлы проекта, включая папку
   .github/workflows.
2. В репозитории открой Settings -> Secrets and variables -> Actions.
3. Создай Repository secret:
   Name: ASTRA_MICROSOFT_CLIENT_ID
   Value: твой Application (client) ID
4. Открой вкладку Actions и запусти workflow "Build ASTRA CLIENT for Windows".
5. После завершения скачай artifact ASTRA-CLIENT-Windows.
6. Внутри будет ASTRA CLIENT.exe.

EXE включает Python и библиотеки. Microsoft Client ID подставляется при сборке.
Не публикуй секреты и не передавай никому refresh token. Данные аккаунта хранятся
локально в %APPDATA%\ASTRA CLIENT\config.json. Для выхода удали этот файл.

ПРИМЕЧАНИЯ
----------
- При первом старте загружаются игровые файлы и Fabric; это может занять время.
- Требуется интернет и установленная Java подходящей версии. Для Minecraft
  1.21.4 нужна Java 21; для 1.16.5 обычно используется Java 8.
- Лаунчер не содержит игровых файлов Minecraft.
- Это ранняя версия 0.4. Если Microsoft изменит OAuth/Xbox требования, потребуется
  обновить регистрацию приложения или авторизационный код.
