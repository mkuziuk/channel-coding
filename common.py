# Начало кода OpenAI Codex
import sys
from fractions import Fraction
from pathlib import Path
from time import perf_counter


def variant(s):
    r = 10 + s % 7
    n = 2 * r + 1 + s % 5
    m = 5 + s % 4
    p = (100, 50, 30, 20)[3 - s % 4]
    t = 2 + s % 3
    print(f"s = {s}, n = {n}, k = {n-r}, r = {r}")
    print(f"m = {m}, N = {2**m-1}, t = {t}, delta = {2*t+1}")
    print(f"p = 1/{p}, eps = 1/{10**(2 + s % 3)}")


def add(a, b):
    # Складываем соответствующие координаты по модулю 2.
    return [(x + y) % 2 for x, y in zip(a, b, strict=True)]


def digits(number, length=0):
    # Сначала идёт коэффициент при 2^0, затем при 2^1 и так далее.
    result = []
    while number or len(result) < length:
        result.append(number % 2)
        number //= 2
    return result


def number(values):
    return sum(x * 2**i for i, x in enumerate(values))


def random_vector(length, rng):
    # Выбираем одно равномерное число от 0 до 2**length - 1.
    return digits(rng.getrandbits(length), length)


def bits(values):
    return "".join(str(x) for x in values)


def vector(text, length):
    if not text or len(text) != length or set(text) - {"0", "1"}:
        raise ValueError(f"нужен двоичный вектор длины {length}")
    return [int(x) for x in text]


def read_vector(arg, length):
    if set(arg) - {"0", "1"} and Path(arg).is_file():
        arg = Path(arg).read_text(encoding="utf-8").strip()
    return vector(arg, length)


def probability(text):
    p = Fraction(text)
    if not 0 < p < Fraction(1, 2):
        raise ValueError("нужно 0 < p < 1/2")
    return p


def noise(n, p, rng):
    error = [0] * n
    for i in range(n):
        if rng.randrange(p.denominator) < p.numerator:
            error[i] = 1
    return error


def run(main):
    start = perf_counter()
    try:
        main()
    except (OSError, ValueError, ArithmeticError, RecursionError) as error:
        sys.exit(f"Ошибка: {error}")
    print(f"Время: {perf_counter() - start:.4f} с", file=sys.stderr)


if __name__ == "__main__":
    variant(10)
# Конец кода OpenAI Codex
