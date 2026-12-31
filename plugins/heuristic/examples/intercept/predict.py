def predict(x, velocity, ticks, width):
    phase = (x + velocity * ticks) % (2 * width)
    return width - abs(phase - width)
