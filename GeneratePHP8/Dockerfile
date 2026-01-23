FROM alpine:latest

LABEL org.opencontainers.image.maintainer="Luis Felipe Sanchez <lfelipe1501@gmail.com>"\
      org.opencontainers.image.authors="lfsystems Community"\
      org.opencontainers.image.description="PHP 8.5 Alpine BASE for LEMP Stack"\
      org.opencontainers.image.documentation="https://github.com/lfelipe1501/LEMPDocker"\
      org.opencontainers.image.title="PHP 8.5 LEMP"\
      org.opencontainers.image.vendor="lfsystems Community"\
      org.opencontainers.image.version="8.5"

# Set Variables
ARG VPHP
ENV TZ=Etc/UTC\
    VPHP=84

# Create user to protect container
RUN addgroup -g 1000 phpusr\
    && adduser phpusr --shell /sbin/nologin\
    --disabled-password --uid 1000 --ingroup phpusr

# Install php and prepare
RUN apk update && apk upgrade --available && sync\
    && apk add --no-cache nano bash vim curl wget sqlite\
    tzdata zip unzip openssl busybox-extras linux-headers\
    php85 php85-fpm php85-pecl-xdebug ghostscript\
    php85-zlib php85-curl php85-session php85-json\
    php85-gd php85-exif php85-zip php85-mysqli supervisor\
    php85-pdo php85-iconv php85-fileinfo php85-xml\
    php85-common php85-intl php85-bcmath php85-dom\
    php85-pdo_mysql php85-xmlwriter php85-phar php85-ctype\
    php85-soap php85-sockets php85-tidy php85-pecl-imagick\
    php85-pgsql php85-sodium php85-tokenizer php85-xmlreader\
    php85-pdo_pgsql php85-simplexml php85-mbstring\
    php85-pear php85-dev gcc musl-dev make ghostscript-fonts\
    && ln -sf /usr/bin/php85 /usr/bin/php\
    && rm -rf /var/lib/apt/lists/* && rm -rf /var/cache/apt/*\
    && rm -rf /tmp/{.}* /tmp/*\
    && rm -rf /var/cache/apk/*

# Installing composer
RUN curl -sS https://getcomposer.org/installer -o composer-setup.php\
    && php composer-setup.php --install-dir=/usr/local/bin --filename=composer\
    && rm -rf composer-setup.php

# Copy EntryPoint Configuration
COPY php.ini /etc/php85/php.ini
COPY www.conf /etc/php85/php-fpm.d/www.conf
COPY 50_xdebug.ini /etc/php85/conf.d/50_xdebug.ini
COPY start.sh /start.sh

# Clear package lists
RUN mkdir -p /var/www/html\
    && cat /usr/share/zoneinfo/${TZ} > /etc/localtime\
    && echo $TZ > /etc/timezone\
    && chown -R 1000:1000 /var/www\
    && chown -R 1000:1000 /var/log\
    && chown 1000:1000 /etc/localtime\
    && chown 1000:1000 /etc/timezone\
    && chown 1000:1000 /start.sh\
    && chmod 777 /start.sh

EXPOSE 9000

USER phpusr
WORKDIR /var/www/html/

# Run the application
CMD ["/start.sh"]

