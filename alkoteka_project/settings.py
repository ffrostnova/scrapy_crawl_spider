
BOT_NAME = "alkoteka_project"

SPIDER_MODULES = ["alkoteka_project.spiders"]
NEWSPIDER_MODULE = "alkoteka_project.spiders"

ROBOTSTXT_OBEY = False

USER_AGENT = "Mozilla/5.0"

DOWNLOADER_MIDDLEWARES = {
    "alkoteka_project.middlewares.SimpleProxyMiddleware": 350
}

DOWNLOAD_DELAY = 0.2
