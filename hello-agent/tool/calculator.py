import ast
import operator


class CalculatorTool:
    name = "calculator"
    description = "用于执行数学表达式计算，例如加减乘除、括号、小数计算。输入应该是一个数学表达式，例如：15 * 2。"

    def __init__(self):
        self.operators = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.Pow: operator.pow,
            ast.USub: operator.neg,
        }

    def _eval(self, node):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return node.value
            raise ValueError("只支持数字计算")

        if isinstance(node, ast.BinOp):
            left = self._eval(node.left)
            right = self._eval(node.right)
            op_type = type(node.op)

            if op_type not in self.operators:
                raise ValueError(f"不支持的运算符: {op_type}")

            return self.operators[op_type](left, right)

        if isinstance(node, ast.UnaryOp):
            operand = self._eval(node.operand)
            op_type = type(node.op)

            if op_type not in self.operators:
                raise ValueError(f"不支持的运算符: {op_type}")

            return self.operators[op_type](operand)

        raise ValueError("非法表达式")

    def run(self, expression: str):
        try:
            tree = ast.parse(expression, mode="eval")
            result = self._eval(tree.body)
            return str(result)
        except Exception as e:
            return f"计算失败: {e}"