"""Поиск максимального значения в десяти числах."""
def maximum(values):
    if len(values) != 10:
        raise ValueError('Требуется ровно 10 чисел')
    result = values[0]
    for value in values[1:]:
        if value > result:
            result = value
    return result

if __name__ == '__main__':
    try:
        values = [int(x) for x in input('Введите 10 целых чисел через пробел\n').split()]
        print('Максимальное число', maximum(values))
    except ValueError as error:
        print('Ошибка ввода', error)
