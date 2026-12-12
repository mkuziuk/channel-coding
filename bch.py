# Начало кода OpenAI Codex
import argparse
import json
from math import gcd
from pathlib import Path

from common import add, bits, digits, number, read_vector, run, vector

CONFIG = Path(__file__).with_name("fields.json")


def remainder(a, b):
    # Деление столбиком над F2. Коэффициенты идут от младшего к старшему.
    degree = len(b) - 1
    result = a.copy()
    for i in range(len(a)-1, degree-1, -1):
        if result[i] == 1:
            start = i - degree
            for j, coefficient in enumerate(b):
                result[start+j] = (result[start+j] + coefficient) % 2
    return result[:degree] + [0] * max(0, degree - len(a))


def product(a, b):
    result = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i+j] = (result[i+j] + x*y) % 2
    return result


def polynomial(f):
    terms = []
    for i in reversed(range(len(f))):
        if f[i] == 1:
            terms.append("1" if i == 0 else "x" if i == 1 else f"x^{i}")
    return " + ".join(terms) or "0"


class Field:
    def __init__(self, m, f):
        if not 3 <= m <= 10:
            raise ValueError("нужно 3 <= m <= 10")
        if len(f) != m + 1 or f[m] != 1:
            raise ValueError("степень многочлена не равна m")
        for divisor in range(2, 2**(m//2 + 1)):
            if not any(remainder(f, digits(divisor))):
                raise ValueError("многочлен приводим")

        self.m = m
        self.f = f
        self.N = 2**m - 1
        # Номер элемента нужен для обращения к таблицам.
        self.coordinates = [digits(i, m) for i in range(2**m)]
        self.sums = {}
        self.power = []
        self.log = [None] * (self.N + 1)
        x = 1
        for i in range(self.N):
            if self.log[x] is not None:
                raise ValueError("корень многочлена не примитивен")
            self.power.append(x)
            self.log[x] = i
            x = number(remainder([0] + self.coordinates[x], f))

    def add(self, a, b):
        if (a, b) not in self.sums:
            result = add(self.coordinates[a], self.coordinates[b])
            self.sums[a, b] = number(result)
        return self.sums[a, b]

    def mul(self, a, b):
        if a == 0 or b == 0:
            return 0
        return self.power[(self.log[a] + self.log[b]) % self.N]

    def div(self, a, b):
        if b == 0:
            raise ValueError("деление на нуль")
        if a == 0:
            return 0
        return self.power[(self.log[a] - self.log[b]) % self.N]

    def parse(self, text):
        if text in ("0", "1"):
            return int(text)
        if text.startswith(("a^", "α^")):
            return self.power[int(text[2:]) % self.N]
        return number(vector(text, self.m))

    def show(self, a):
        power = f"a^{self.log[a]}" if a else "нуль"
        return f"{bits(self.coordinates[a])} ({power})"


def elements(field, data):
    if len(data) == 1 and Path(data[0]).is_file():
        data = Path(data[0]).read_text(encoding="utf-8").split()
    if not data:
        raise ValueError("нужна последовательность элементов поля")
    return [field.parse(x) for x in data]


def read_field(m, path):
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if not 3 <= m <= 10:
        raise ValueError("нужно 3 <= m <= 10")
    if not isinstance(config, dict) or not isinstance(config.get(str(m)), str):
        raise ValueError(f"нет многочлена для m = {m}")
    f = config[str(m)]
    return Field(m, vector(f, len(f)))


def calculate(field, a, b):
    print("Сумма:", field.show(field.add(a, b)))
    print("Произведение:", field.show(field.mul(a, b)))
    print("Частное:", field.show(field.div(a, b)) if b else "деление на нуль невозможно")
    root = a
    for _ in range(field.m-1):
        root = field.mul(root, root)
    print("Квадратный корень из первого:", field.show(root))
    print("Порядок первого:", field.N // gcd(field.log[a], field.N) if a else "не определён")


def cyclotomic_class(j, n):
    group = [j]
    i = 2*j % n
    while i != j:
        group.append(i)
        i = 2*i % n
    return group


def minimal(field, group):
    # Умножаем многочлен на x + a^i для каждого i из класса.
    coefficients = [1]
    for i in group:
        result = [0] + coefficients
        for j, c in enumerate(coefficients):
            result[j] = field.add(result[j], field.mul(c, field.power[i]))
        coefficients = result
    return coefficients


class BCH:
    def __init__(self, field, t, verbose=False):
        self.field = field
        self.N = field.N
        self.t = t
        if t < 1 or 2*t >= self.N:
            raise ValueError("нужно t >= 1 и 2t < N")
        self.g = [1]
        seen = {}
        for j in range(1, 2*t, 2):
            if j in seen:
                if verbose:
                    print(f"C_{j} = C_{seen[j]}, M_{j} = M_{seen[j]}")
                continue
            group = cyclotomic_class(j, self.N)
            for i in group:
                seen[i] = j
            f = minimal(field, group)
            self.g = product(self.g, f)
            if verbose:
                print(f"C_{j} = {group}, M_{j} = {polynomial(f)}")
        self.r = len(self.g) - 1
        self.K = self.N - self.r
        if self.K < 1:
            raise ValueError("K < 1, код не создан")

    def description(self):
        m = self.field.m
        return {"m": m, "f": bits(self.field.f), "t": self.t,
                "N": self.N, "K": self.K, "g": bits(self.g)}

    def encode(self, u):
        # Младшие r коэффициентов занимает остаток, остальные — сообщение.
        checks = remainder([0] * self.r + u, self.g)
        word = checks + u
        if any(remainder(word, self.g)):
            raise ValueError("слово не делится на g")
        return word


def read_code(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("f"), str):
        raise ValueError("нужно описание кода БЧХ")
    if any(type(data.get(key)) is not int for key in ("m", "t", "N", "K")):
        raise ValueError("нужны целые m, t, N, K")
    field = Field(data["m"], vector(data["f"], len(data["f"])))
    code = BCH(field, data["t"])
    if data != code.description():
        raise ValueError("описание кода не совпадает с вычисленными параметрами")
    return code


def spectrum(code):
    if code.K > 21:
        raise ValueError("для спектра нужно K <= 21")
    counts = [0] * (code.N + 1)

    # Для каждого i берём или пропускаем слагаемое x^i g(x).
    rows = [[0] * i + code.g + [0] * (code.K-1-i) for i in range(code.K)]

    def visit(i, word):
        if i == code.K:
            counts[sum(word)] += 1
            return
        visit(i+1, word)
        visit(i+1, add(word, rows[i]))

    visit(0, [0] * code.N)
    d = next(i for i in range(1, code.N+1) if counts[i])
    print("Спектр:", *counts)
    print(f"d = {d}, delta = {2*code.t+1}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", type=int, choices=[1, 2, 3, 4], default=1)
    parser.add_argument("--config", default=CONFIG)
    parser.add_argument("--table", action="store_true")
    parser.add_argument("--spectrum", action="store_true")
    parser.add_argument("--code", default="bch.json")
    parser.add_argument("data", nargs="+")
    args = parser.parse_args()
    if args.table and args.mode != 1:
        raise ValueError("--table используется в режиме 1")
    if args.spectrum and args.mode != 3:
        raise ValueError("--spectrum используется в режиме 3")
    if args.mode == 4:
        path, message = args.data
        code = read_code(path)
        u = read_vector(message, code.K)
        print("c =", bits(code.encode(u)))
        return

    field = read_field(int(args.data[0]), args.config)
    if args.mode == 1:
        if len(args.data) != 1:
            raise ValueError("укажите только m")
        print(f"f = {polynomial(field.f)}, неприводим, порядок a = {field.N}")
        if args.table:
            for i, x in enumerate(field.power):
                print(f"a^{i} = {bits(field.coordinates[x])}")
    elif args.mode == 2:
        a, b = elements(field, args.data[1:])
        calculate(field, a, b)
    else:
        _, t = args.data
        code = BCH(field, int(t), verbose=True)
        print("g =", polynomial(code.g))
        print(f"N = {code.N}, K = {code.K}, deg g = {code.r}")
        if args.spectrum:
            spectrum(code)
        Path(args.code).write_text(json.dumps(code.description(), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run(main)
# Конец кода OpenAI Codex
