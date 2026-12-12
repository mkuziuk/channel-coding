# Начало кода OpenAI Codex
import argparse
from fractions import Fraction
from math import comb, log2
from pathlib import Path
from random import Random

from common import add, bits, digits, noise, probability, random_vector, read_vector, run, vector


def check_size(n, k):
    if not 1 <= k < n:
        raise ValueError("нужно 1 <= k < n")
    if n - k > 16:
        raise ValueError("для таблицы нужно n - k <= 16")


def unit(i, length):
    result = [0] * length
    result[i] = 1
    return result


def random_matrix(n, k, seed):
    check_size(n, k)
    rng = Random(seed)
    return [unit(i, k) + random_vector(n-k, rng) for i in range(k)]


def read_matrix(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if not lines:
        raise ValueError("пустая матрица")
    n, k = len(lines[0]), len(lines)
    check_size(n, k)
    rows = [vector(line, n) for line in lines]
    for i, row in enumerate(rows):
        if row[:k] != unit(i, k):
            raise ValueError("слева в G должна быть единичная матрица")
    return rows


def check_columns(rows):
    # Строки G0 становятся первыми k столбцами H.
    k = len(rows)
    r = len(rows[0]) - k
    return [row[k:] for row in rows] + [unit(i, r) for i in range(r)]


def linear_combination(coefficients, vectors):
    # При кодировании складываем строки G, при поиске синдрома — столбцы H.
    result = [0] * len(vectors[0])
    for i, x in enumerate(coefficients):
        if x == 1:
            result = add(result, vectors[i])
    return result


def syndrome_table(columns, r):
    # Ключ — синдром, значение — позиции единиц в его лидере.
    leaders = {(0,) * r: []}
    distance = len(columns) + 1
    for i, column in enumerate(columns):
        h = tuple(column)
        # Если добавить i к старому лидеру синдрома h, получится слово кода.
        if h in leaders:
            distance = min(distance, len(leaders[h]) + 1)

        # Каждый столбец можно использовать только один раз.
        previous = leaders.copy()
        for s, positions in previous.items():
            target = tuple(add(s, h))
            if target not in leaders or len(positions) + 1 < len(leaders[target]):
                leaders[target] = positions + [i]
    if len(leaders) != 2**r:
        raise ValueError("проверочная матрица неполного ранга")
    return leaders, distance


def leader_vector(leaders, s, n):
    error = [0] * n
    for i in leaders[tuple(s)]:
        error[i] = 1
    return error


def spectrum(leaders, n):
    counts = [0] * (n + 1)
    for positions in leaders.values():
        counts[len(positions)] += 1
    return counts


def error_probability(counts, p):
    n = len(counts) - 1
    return 1 - sum(a * p**i * (1-p)**(n-i) for i, a in enumerate(counts) if a)


def bounds(n, r):
    volume = 1
    t = 0
    while volume + comb(n, t+1) <= 2**r:
        t += 1
        volume += comb(n, t)

    volume = 1
    d = 2
    while d < n and volume + comb(n-1, d-1) < 2**r:
        volume += comb(n-1, d-1)
        d += 1
    print("Верхние границы: Хэмминг", 2*t+2, "Синглтон", r+1)
    print("Варшамов — Гильберт: существует код с d >=", d)


def build(rows, p, path, show_table):
    n, k = len(rows[0]), len(rows)
    r = n - k
    columns = check_columns(rows)
    leaders, d = syndrome_table(columns, r)
    counts = spectrum(leaders, n)
    pe = error_probability(counts, p)
    Path(path).write_text("\n".join(bits(row) for row in rows) + "\n", encoding="utf-8")
    print(f"n = {n}, k = {k}, d = {d}, радиус исправления = {(d-1)//2}")
    print("Спектр лидеров:", *counts)
    print(f"Сумма = {sum(counts)}, 2^{r} = {2**r}, совпадает: {sum(counts) == 2**r}")
    print(f"P = {pe} ~ {float(pe):.10g}")
    bounds(n, r)
    if show_table or r <= 4:
        print("H:")
        for i in range(r):
            print(bits(h[i] for h in columns))
        print("Синдром Лидер")
        for i in range(2**r):
            s = digits(i, r)
            print(bits(s), bits(leader_vector(leaders, s, n)))


def find_rate(n, p, eps, seed):
    if n < 2 or not 0 < eps < 1:
        raise ValueError("нужно n >= 2 и 0 < eps < 1")
    best = None
    print("k P (приближённо) P (точно)")
    for r in range(1, min(n, 17)):
        k = n - r
        columns = check_columns(random_matrix(n, k, seed))
        leaders, _ = syndrome_table(columns, n-k)
        pe = error_probability(spectrum(leaders, n), p)
        print(k, f"{float(pe):.10g}", pe)
        if best is None and pe <= eps:
            best = k
    if best is None:
        print("Среди проверенных кодов подходящего нет")
    else:
        capacity = 1 + p*log2(p) + (1-p)*log2(1-p)
        print(f"Максимум k = {best}, k/n = {best/n:.8f}, c(p) = {capacity:.8f}")


def simulate(rows, p, count, rng):
    n, k = len(rows[0]), len(rows)
    columns = check_columns(rows)
    leaders, _ = syndrome_table(columns, n-k)
    pe = error_probability(spectrum(leaders, n), p)
    errors = 0
    for _ in range(count):
        word = linear_combination(random_vector(k, rng), rows)
        y = add(word, noise(n, p, rng))
        s = linear_combination(y, columns)
        error = leader_vector(leaders, s, n)
        decoded = add(y, error)
        errors += decoded != word
    freq = Fraction(errors, count)
    print(f"Ошибки: {errors}/{count} = {float(freq):.8f}, |частота - P| = {float(abs(freq-pe)):.8f}")


def prange(n, r, w):
    if not 1 <= r < n or not 0 <= w <= r:
        raise ValueError("нужно 1 <= r < n и 0 <= w <= r")
    a = Fraction(comb(n, w), comb(r, w))
    print(f"Строк: {2**r}, бит: {n*2**r}, A = {a}, A*r^2*n = {a*r*r*n}")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mode", type=int, choices=[1, 2, 3, 4], default=1)
    mode.add_argument("--simulate", type=int)
    mode.add_argument("--prange-bound", action="store_true")
    parser.add_argument("--seed", type=int, default=10)
    parser.add_argument("--code", default="linear.txt")
    parser.add_argument("--table", action="store_true")
    errors = parser.add_mutually_exclusive_group()
    errors.add_argument("--error")
    errors.add_argument("--p")
    parser.add_argument("data", nargs="+")
    args = parser.parse_args()
    rng = Random(args.seed)
    if args.mode != 2 and (args.error is not None or args.p is not None):
        raise ValueError("--error и --p используются в режиме 2")
    if args.table and (args.mode != 1 or args.simulate is not None or args.prange_bound):
        raise ValueError("--table используется при построении кода")

    if args.prange_bound:
        n, r, w = map(int, args.data)
        prange(n, r, w)
    elif args.simulate is not None:
        path, p = args.data
        if args.simulate < 1:
            raise ValueError("нужно T >= 1")
        simulate(read_matrix(path), probability(p), args.simulate, rng)
    elif args.mode == 1:
        p = probability(args.data[0])
        if len(args.data) == 2:
            rows = read_matrix(args.data[1])
        else:
            n, k = map(int, args.data[1:])
            rows = random_matrix(n, k, args.seed)
        build(rows, p, args.code, args.table)
    elif args.mode == 4:
        n, p, eps = args.data
        find_rate(int(n), probability(p), Fraction(eps), args.seed)
    else:
        path, data = args.data
        rows = read_matrix(path)
        n, k = len(rows[0]), len(rows)
        if args.mode == 2:
            word = linear_combination(read_vector(data, k), rows)
            error = [0] * n
            if args.error is not None:
                error = read_vector(args.error, n)
            elif args.p is not None:
                error = noise(n, probability(args.p), rng)
            print("c =", bits(word), "e =", bits(error), "y =", bits(add(word, error)))
        else:
            y = read_vector(data, n)
            columns = check_columns(rows)
            leaders, _ = syndrome_table(columns, n-k)
            s = linear_combination(y, columns)
            error = leader_vector(leaders, s, n)
            word = add(y, error)
            print("Синдром:", bits(s), "лидер:", bits(error))
            print("c =", bits(word), "u =", bits(word[:k]))


if __name__ == "__main__":
    run(main)
# Конец кода OpenAI Codex
