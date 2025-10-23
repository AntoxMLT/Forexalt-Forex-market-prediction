from .interface.app import ForexDesk

def start_app():
    app = ForexDesk()
    app.mainloop()

if __name__ == "__main__":
    start_app()
