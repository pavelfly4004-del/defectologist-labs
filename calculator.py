"""Учебный калькулятор для расчёта времени занятий."""
import operator
import math

OPERATIONS = {'+':operator.add, '-':operator.sub, '*':operator.mul, '/':operator.truediv}

def calculate(a, operation, b):
    if not math.isfinite(a) or not math.isfinite(b):
        raise ValueError('Введите конечные числа')
    if operation not in OPERATIONS:
        raise ValueError('Неизвестная операция')
    if operation == '/' and b == 0:
        raise ValueError('Деление на ноль невозможно')
    result = OPERATIONS[operation](a, b)
    if not math.isfinite(result):
        raise ValueError('Результат выходит за допустимые пределы')
    return result

if __name__ == '__main__':
    try:
        a = float(input('Первое число\n'))
        operation = input('Операция (+ - * /)\n').strip()
        b = float(input('Второе число\n'))
        print('Результат', calculate(a, operation, b))
    except ValueError as error:
        print('Ошибка', error)
