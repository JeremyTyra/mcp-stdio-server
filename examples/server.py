from minimcp import Server

server = Server("example")


@server.tool
def word_count(text: str) -> int:
    """Count the words in a piece of text."""
    return len(text.split())


@server.tool
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


if __name__ == "__main__":
    server.serve()
