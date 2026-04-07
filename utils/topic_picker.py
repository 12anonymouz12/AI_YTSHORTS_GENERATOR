import random

from config import AppConfig


class TopicPicker:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def pick(self) -> str:
        return random.choice(self.config.allowed_topics)
