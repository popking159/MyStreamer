class ItemList(list):
    def __init__(self, items=None, pagination=None):
        super().__init__(items or [])
        self.pagination = pagination or {}
