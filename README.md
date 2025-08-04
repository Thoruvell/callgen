## Ставим зависимости
```bash
apt install -y python3 python3-pip python3-venv python3-dev mariadb-server mariadb-client libmariadb-dev build-essential dpkg-dev debhelper fakeroot git make unzip
```
```bash
```
## Настройка MariaDB
Запустим скрипт безопасной установки
```bash
mysql_secure_installation
```

Создадим базу данных `callgen` и пользователя `callgen` с паролем `callgen123`
```bash
mysql -u root -p << EOF
CREATE DATABASE IF NOT EXISTS callgen CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'callgen'@'localhost' IDENTIFIED BY 'callgen123';
GRANT ALL PRIVILEGES ON callgen.* TO 'callgen'@'localhost';
FLUSH PRIVILEGES;
EOF
```
## Настроим права для директории Asterisk:
Создадим группу asterisk если её нет
```bash
groupadd -f asterisk
```
Добавим будущего пользователя callgen в группу asterisk
```bash
usermod -a -G asterisk callgen
chmod g+w /var/spool/asterisk/outgoing
```
Убедимся, что директория доступна для записи
```bash
chmod 775 /var/spool/asterisk/outgoing
chown asterisk:asterisk /var/spool/asterisk/outgoing
```
## Создадим временную папку, помести в неё проект с исходным кодом callgen.zip и разархивируем
```bash
mkdir /tmp/callgentmp
```
```bash
cd /tmp/callgentmp/callgen
```
```bash
cd /tmp/callgentmp/callgen
```
```bash
unzip callgen.zip
```
## Соберём deb-пакет
```bash
cd callgen
```
```bash
make build-deb
```
## Установим собранный deb-пакет, запустим, и добавим в автозагрузку
```bash
dpkg -i callgen_1.0.0_all.deb
```
Добавим в автозагрузку и запустим
```bash
systemctl enable --now callgen
```
## Готово
Теперь переходим в браузер, по адресу `http://localhost:8080`
`Логин - admin`
`Пароль - admin123`