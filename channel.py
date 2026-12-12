# Начало кода OpenAI Codex
import argparse
from math import comb, sqrt
from pathlib import Path
from random import Random

from bch import CONFIG, elements, read_code, read_field, remainder
from common import add, bits, digits, noise, number, probability, random_vector, run, vector
from linear import leader_vector, syndrome_table


def solve(field, sequence, length):
    # Строка системы: s[j-1], ..., s[j-L] и правая часть s[j].
    rows = [sequence[j-length:j][::-1] + [sequence[j]]
            for j in range(length, len(sequence))]
    pivots = []
    for col in range(length):
        k = len(pivots)
        pivot = next((i for i in range(k, len(rows)) if rows[i][col]), None)
        if pivot is None:
            continue
        rows[k], rows[pivot] = rows[pivot], rows[k]
        divisor = rows[k][col]
        rows[k] = [field.div(x, divisor) for x in rows[k]]
        for i, row in enumerate(rows):
            if i != k and row[col]:
                factor = row[col]
                for j in range(col, length+1):
                    row[j] = field.add(row[j], field.mul(factor, rows[k][j]))
        pivots.append(col)

    if any(row[-1] for row in rows[len(pivots):]):
        return None
    # Свободные переменные оставляем равными нулю.
    coeff = [0] * length
    for i, col in enumerate(pivots):
        coeff[col] = rows[i][-1]
    return coeff, len(pivots) == length


def polynomial(field, coefficients, variable):
    terms = []
    for i, c in enumerate(coefficients):
        if c == 0:
            continue
        factor = "1" if c == 1 else f"a^{field.log[c]}"
        if i == 0:
            terms.append(factor)
        else:
            power = variable if i == 1 else f"{variable}^{i}"
            terms.append(power if c == 1 else factor + " " + power)
    return " + ".join(terms)


def connection(field, sequence, limit, verbose=False):
    for length in range(limit+1):
        solution = solve(field, sequence, length)
        if verbose:
            print(f"L = {length}:", "совместна" if solution else "несовместна")
        if solution is not None:
            coeff, unique = solution
            if verbose:
                print("C(z) =", polynomial(field, [1] + coeff, "z"))
                if not unique:
                    print("Решение не единственно")
            return coeff
    return None


def syndromes(code, y):
    positions = [i for i, x in enumerate(y) if x == 1]
    result = []
    for j in range(1, 2*code.t+1):
        s = 0
        for i in positions:
            s = code.field.add(s, code.field.power[i*j % code.N])
        result.append(s)
    return result


def locate(code, values, verbose=False):
    field = code.field
    coeff = connection(field, values, code.t, verbose)
    if coeff is None:
        return None
    if verbose:
        print("Локатор Λ(X) =", polynomial(field, coeff[::-1] + [1], "X"))
    error = [0] * code.N
    if not coeff:
        return error
    for i, x in enumerate(field.power):
        value = 1
        for c in coeff:
            value = field.add(field.mul(value, x), c)
        if value == 0:
            error[i] = 1
    if sum(error) != len(coeff):
        return None
    return error


def decode(code, y):
    error = locate(code, syndromes(code, y))
    if error is None:
        return None
    word = add(y, error)
    if any(remainder(word, code.g)):
        return None
    return word


def by_syndrome(code, values):
    if len(values) != 2*code.t:
        raise ValueError(f"нужно {2*code.t} синдромов")
    error = locate(code, values, verbose=True)
    if error is None or syndromes(code, error) != values:
        print("отказ")
    else:
        print("Позиции ошибок:", [i for i, x in enumerate(error) if x == 1])


def send(code, path, p, rng, out):
    data = Path(path).read_bytes()
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("входной файл не в UTF-8")
    stream = []
    for byte in data:
        stream.extend(digits(byte, 8))
    with open(out, "w", encoding="utf-8") as file:
        print(len(data), file=file)
        for start in range(0, len(stream), code.K):
            block = stream[start:start+code.K]
            block += [0] * (code.K - len(block))
            word = code.encode(block)
            error = noise(code.N, p, rng)
            y = add(word, error)
            print("u =", bits(block), "c =", bits(word), "e =", bits(error), "y =", bits(y))
            print(bits(y), file=file)


def receive(code, path, out):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].isdecimal():
        raise ValueError("в первой строке нужно число исходных байтов")
    size = int(lines[0])
    if len(lines)-1 != (8*size + code.K-1) // code.K:
        raise ValueError("число блоков не соответствует длине текста")
    stream = []
    for line in lines[1:]:
        y = vector(line, code.N)
        word = decode(code, y)
        if word is None:
            print("y =", line, "отказ, вектор ошибок и слово не найдены")
            word = y
        else:
            status = "без изменений" if word == y else "исправлено"
            print("y =", line, status, "e' =", bits(add(word, y)), "c =", bits(word))
        block = word[code.r:]
        stream.extend(block)
        print("u =", bits(block))
    data = bytes(number(stream[i:i+8]) for i in range(0, 8*size, 8))
    Path(out).write_bytes(data)
    try:
        print("Текст:", data.decode("utf-8") or "(пустой файл)")
    except UnicodeDecodeError:
        print("Некорректный UTF-8 после декодирования, байты сохранены")


def simulate(code, p, count, rng):
    if count < 1:
        raise ValueError("нужно B >= 1")
    n, t = code.N, code.t
    leaders = None
    if code.r <= 16:
        columns = [remainder([0] * i + [1], code.g) for i in range(n)]
        leaders, _ = syndrome_table(columns, code.r)

    success = refusals = wrong = table_errors = 0
    for _ in range(count):
        word = code.encode(random_vector(code.K, rng))
        error = noise(n, p, rng)
        y = add(word, error)
        decoded = decode(code, y)
        if decoded is None:
            refusals += 1
        elif decoded == word:
            success += 1
        else:
            wrong += 1
        if (decoded != word) != (sum(error) > t):
            raise ValueError("нарушена поблочная проверка")
        if leaders is not None:
            s = remainder(y, code.g)
            corrected = add(y, leader_vector(leaders, s, n))
            table_errors += corrected != word

    tail = 1 - sum(comb(n, j) * p**j * (1-p)**(n-j) for j in range(t+1))
    print("Поблочная проверка пройдена, B =", count)
    print(f"P(wt > {t}) = {tail} ~ {float(tail):.10g}")
    for name, total in [("Успех", success), ("Отказ", refusals), ("Ложное исправление", wrong),
                        ("Неуспех БЧХ", refusals + wrong)]:
        freq = total / count
        estimate = float(tail) if name == "Неуспех БЧХ" else freq
        se = sqrt(estimate * (1-estimate) / count)
        print(f"{name}: {total}/{count} = {freq:.6f}, стандартная ошибка {se:.6f}")
    if leaders is not None:
        print(f"Ошибки по таблице: {table_errors}/{count} = {table_errors/count:.6f}")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mode", type=int, choices=[1, 2], default=1)
    mode.add_argument("--syndrome", action="store_true")
    mode.add_argument("--lfsr", action="store_true")
    mode.add_argument("--simulate", type=int)
    parser.add_argument("--seed", type=int, default=10)
    parser.add_argument("--config", default=CONFIG)
    parser.add_argument("--out")
    parser.add_argument("code")
    parser.add_argument("data", nargs="+")
    args = parser.parse_args()
    if args.lfsr:
        field = read_field(int(args.code), args.config)
        sequence = elements(field, args.data)
        connection(field, sequence, len(sequence), verbose=True)
        return

    code = read_code(args.code)
    rng = Random(args.seed)
    if args.syndrome:
        by_syndrome(code, elements(code.field, args.data))
    elif args.simulate is not None:
        p, = args.data
        simulate(code, probability(p), args.simulate, rng)
    elif args.mode == 1:
        path, p = args.data
        send(code, path, probability(p), rng, args.out or "channel.txt")
    else:
        path, = args.data
        receive(code, path, args.out or "decoded.txt")


if __name__ == "__main__":
    run(main)
# Конец кода OpenAI Codex
