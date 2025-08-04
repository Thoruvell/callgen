PACKAGE_NAME = callgen
VERSION = 1.0.0
ARCH = all
BUILD_DIR = build
DEB_DIR = $(BUILD_DIR)/$(PACKAGE_NAME)_$(VERSION)_$(ARCH)
INSTALL_DIR = /opt/callgen

.PHONY: all clean install build-deb install-deb

all: build-deb

clean:
	rm -rf $(BUILD_DIR)
	rm -f *.deb

prepare-dirs:
	mkdir -p $(DEB_DIR)/DEBIAN
	mkdir -p $(DEB_DIR)/opt/callgen/app
	mkdir -p $(DEB_DIR)/opt/callgen/templates
	mkdir -p $(DEB_DIR)/opt/callgen/static
	mkdir -p $(DEB_DIR)/etc/systemd/system
	mkdir -p $(DEB_DIR)/usr/share/doc/callgen

copy-files: prepare-dirs
	# Копирование исходных файлов
	cp app/*.py $(DEB_DIR)/opt/callgen/app/
	cp -r templates/* $(DEB_DIR)/opt/callgen/templates/ 2>/dev/null || true
	cp -r static/* $(DEB_DIR)/opt/callgen/static/ 2>/dev/null || true
	cp requirements.txt $(DEB_DIR)/opt/callgen/
	cp callgen.service $(DEB_DIR)/etc/systemd/system/
	
	# Создание скрипта установки
	echo '#!/bin/bash' > $(DEB_DIR)/opt/callgen/setup.sh
	echo 'cd /opt/callgen' >> $(DEB_DIR)/opt/callgen/setup.sh
	echo 'python3 -m venv venv' >> $(DEB_DIR)/opt/callgen/setup.sh
	echo 'venv/bin/pip install -r requirements.txt' >> $(DEB_DIR)/opt/callgen/setup.sh
	chmod +x $(DEB_DIR)/opt/callgen/setup.sh

create-control: copy-files
	echo "Package: $(PACKAGE_NAME)" > $(DEB_DIR)/DEBIAN/control
	echo "Version: $(VERSION)" >> $(DEB_DIR)/DEBIAN/control
	echo "Section: misc" >> $(DEB_DIR)/DEBIAN/control
	echo "Priority: optional" >> $(DEB_DIR)/DEBIAN/control
	echo "Architecture: $(ARCH)" >> $(DEB_DIR)/DEBIAN/control
	echo "Depends: python3 (>= 3.11), python3-venv, python3-pip, mysql-server | mariadb-server" >> $(DEB_DIR)/DEBIAN/control
	echo "Maintainer: CallGen Team <admin@example.com>" >> $(DEB_DIR)/DEBIAN/control
	echo "Description: Asterisk Call Campaign Management Service" >> $(DEB_DIR)/DEBIAN/control
	echo " CallGen is a web service for managing Asterisk call campaigns" >> $(DEB_DIR)/DEBIAN/control
	echo " with features like number upload, campaign configuration," >> $(DEB_DIR)/DEBIAN/control
	echo " and automated call file generation." >> $(DEB_DIR)/DEBIAN/control

create-scripts: create-control
	# postinst скрипт
	echo '#!/bin/bash' > $(DEB_DIR)/DEBIAN/postinst
	echo 'set -e' >> $(DEB_DIR)/DEBIAN/postinst
	echo '' >> $(DEB_DIR)/DEBIAN/postinst
	echo '# Создание пользователя' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'if ! id -u callgen > /dev/null 2>&1; then' >> $(DEB_DIR)/DEBIAN/postinst
	echo '    useradd -r -s /bin/false -d /opt/callgen callgen' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'fi' >> $(DEB_DIR)/DEBIAN/postinst
	echo '' >> $(DEB_DIR)/DEBIAN/postinst
	echo '# Создание директорий' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'mkdir -p /tmp/callgen' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'chown callgen:callgen /tmp/callgen' >> $(DEB_DIR)/DEBIAN/postinst
	echo '' >> $(DEB_DIR)/DEBIAN/postinst
	echo '# Установка прав' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'chown -R callgen:callgen /opt/callgen' >> $(DEB_DIR)/DEBIAN/postinst
	echo '' >> $(DEB_DIR)/DEBIAN/postinst
	echo '# Установка зависимостей Python' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'su - callgen -s /bin/bash -c "cd /opt/callgen && /opt/callgen/setup.sh"' >> $(DEB_DIR)/DEBIAN/postinst
	echo '' >> $(DEB_DIR)/DEBIAN/postinst
	echo '# Создание базы данных' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'if command -v mysql >/dev/null 2>&1; then' >> $(DEB_DIR)/DEBIAN/postinst
	echo '    mysql -e "CREATE DATABASE IF NOT EXISTS callgen;" 2>/dev/null || true' >> $(DEB_DIR)/DEBIAN/postinst
	echo '    mysql -e "CREATE USER IF NOT EXISTS '"'"'callgen'"'"'@'"'"'localhost'"'"' IDENTIFIED BY '"'"'callgen123'"'"';" 2>/dev/null || true' >> $(DEB_DIR)/DEBIAN/postinst
	echo '    mysql -e "GRANT ALL PRIVILEGES ON callgen.* TO '"'"'callgen'"'"'@'"'"'localhost'"'"';" 2>/dev/null || true' >> $(DEB_DIR)/DEBIAN/postinst
	echo '    mysql -e "FLUSH PRIVILEGES;" 2>/dev/null || true' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'fi' >> $(DEB_DIR)/DEBIAN/postinst
	echo '' >> $(DEB_DIR)/DEBIAN/postinst
	echo '# Перезагрузка systemd' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'systemctl daemon-reload' >> $(DEB_DIR)/DEBIAN/postinst
	echo '' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'echo "CallGen установлен. Для запуска выполните: systemctl start callgen"' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'echo "Веб-интерфейс будет доступен по адресу: http://localhost:8080"' >> $(DEB_DIR)/DEBIAN/postinst
	echo 'echo "Логин/пароль по умолчанию: admin/admin123 или operator/operator123"' >> $(DEB_DIR)/DEBIAN/postinst
	chmod 755 $(DEB_DIR)/DEBIAN/postinst
	
	# prerm скрипт
	echo '#!/bin/bash' > $(DEB_DIR)/DEBIAN/prerm
	echo 'set -e' >> $(DEB_DIR)/DEBIAN/prerm
	echo 'if systemctl is-active --quiet callgen; then' >> $(DEB_DIR)/DEBIAN/prerm
	echo '    systemctl stop callgen' >> $(DEB_DIR)/DEBIAN/prerm
	echo 'fi' >> $(DEB_DIR)/DEBIAN/prerm
	echo 'if systemctl is-enabled --quiet callgen; then' >> $(DEB_DIR)/DEBIAN/prerm
	echo '    systemctl disable callgen' >> $(DEB_DIR)/DEBIAN/prerm
	echo 'fi' >> $(DEB_DIR)/DEBIAN/prerm
	chmod 755 $(DEB_DIR)/DEBIAN/prerm

build-deb: create-scripts
	dpkg-deb --build $(DEB_DIR)
	mv $(BUILD_DIR)/*.deb .
	@echo "Пакет создан: $(PACKAGE_NAME)_$(VERSION)_$(ARCH).deb"

install-deb: build-deb
	sudo dpkg -i $(PACKAGE_NAME)_$(VERSION)_$(ARCH).deb

install:
	# Прямая установка без создания deb-пакета
	sudo mkdir -p $(INSTALL_DIR)/app
	sudo mkdir -p $(INSTALL_DIR)/templates  
	sudo mkdir -p $(INSTALL_DIR)/static
	sudo cp app/*.py $(INSTALL_DIR)/app/
	sudo cp -r templates/* $(INSTALL_DIR)/templates/ 2>/dev/null || true
	sudo cp -r static/* $(INSTALL_DIR)/static/ 2>/dev/null || true
	sudo cp requirements.txt $(INSTALL_DIR)/
	sudo cp callgen.service /etc/systemd/system/
	
	# Создание пользователя
	sudo useradd -r -s /bin/false -d /opt/callgen callgen 2>/dev/null || true
	
	# Установка прав
	sudo chown -R callgen:callgen $(INSTALL_DIR)
	sudo mkdir -p /tmp/callgen
	sudo chown callgen:callgen /tmp/callgen
	
	# Установка зависимостей
	cd $(INSTALL_DIR) && sudo -u callgen python3 -m venv venv
	cd $(INSTALL_DIR) && sudo -u callgen venv/bin/pip install -r requirements.txt
	
	# Перезагрузка systemd
	sudo systemctl daemon-reload
	
	@echo "CallGen установлен. Для запуска: sudo systemctl start callgen"
