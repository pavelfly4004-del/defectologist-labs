"""Учебный калькулятор для расчёта времени занятий."""
import operator

OPERATIONS = {'+':operator.add, '-':operator.sub, '*':operator.mul, '/':operator.truediv}

def calculate(a, operation, b):
    if operation not in OPERATIONS:
        raise ValueError('Неизвестная операция')
    if operation == '/' and b == 0:
        raise ValueError('Деление на ноль невозможно')
    return OPERATIONS[operation](a, b)

if __name__ == '__main__':
    try:
        a = float(input('Первое число\n'))
        operation = input('Операция (+ - * /)\n').strip()
        b = float(input('Второе число\n'))
        print('Результат', calculate(a, operation, b))
    except ValueError as error:
        print('Ошибка', error)
