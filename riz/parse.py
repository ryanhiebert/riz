from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .lex import (
    AndToken,
    ColonToken,
    CommaToken,
    DedentToken,
    DotToken,
    EqualsToken,
    EqualToken,
    GreaterOrEqualToken,
    GreaterThanToken,
    IdentifierToken,
    IndentToken,
    IntegerToken,
    LeftBraceToken,
    LeftParenthesisToken,
    LessOrEqualToken,
    LessThanToken,
    MinusToken,
    NewlineToken,
    NotEqualToken,
    NotToken,
    OrToken,
    PlusToken,
    RightBraceToken,
    RightParenthesisToken,
    SlashToken,
    StarToken,
    StringToken,
    Token,
)
from .result import Err, Ok, Result


@dataclass(frozen=True)
class RizParseError: ...


@dataclass(frozen=True)
class IntLiteral:
    value: int


@dataclass(frozen=True)
class StringLiteral:
    value: str


@dataclass(frozen=True)
class BoolLiteral:
    value: bool


@dataclass(frozen=True)
class VariantLiteral:
    constructor: str
    value: Expr | None


@dataclass(frozen=True)
class Variable:
    name: str


@dataclass(frozen=True)
class Use:
    """The statically resolved root module namespace."""


@dataclass(frozen=True)
class Negate:
    operand: Expr


@dataclass(frozen=True)
class Add:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class Subtract:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class Multiply:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class Divide:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class LessThan:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class GreaterThan:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class LessOrEqual:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class GreaterOrEqual:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class Equal:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class NotEqual:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class And:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class Or:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class Not:
    operand: Expr


# A conditional `if c: a else: b` — an expression yielding the taken branch's
# value. Both branches must share a type (the checker's rule); eval runs only
# the branch the condition selects.
@dataclass(frozen=True)
class Conditional:
    condition: Expr
    consequent: Expr
    alternative: Expr


# A loop `while c: body` — an expression of type Unit; the body runs for effect
# (its value is discarded) while the condition holds.
@dataclass(frozen=True)
class WhileLoop:
    condition: Expr
    body: Expr


@dataclass(frozen=True)
class ForLoop:
    name: str
    iterable: Expr
    body: Expr


# A sequence of statements (newline-separated, or an indented body). It runs them
# in order and evaluates to the last one's value — the top-level program is one.
@dataclass(frozen=True)
class Block:
    statements: tuple[Expr, ...]


# A binding's left-hand side is a pattern: either a name or a recursively nested
# positional product. The same patterns are used by assignments and functions.
@dataclass(frozen=True)
class Bind:
    name: str


@dataclass(frozen=True)
class ProductPattern:
    items: tuple[Pattern, ...]


@dataclass(frozen=True)
class NamedPattern:
    names: tuple[str, ...]


Pattern = Bind | ProductPattern | NamedPattern


@dataclass(frozen=True)
class ProductLiteral:
    items: tuple[Expr, ...]


# Assignment is an *expression* that evaluates to `Unit` (riz is
# expression-oriented), so `Binding` lives in `Expr` and nests freely — misuse
# like `1 + (x = 5)` is left for the type checker (Int + Unit), not the grammar.
# `=` is non-recursive: its right side is parsed in the surrounding scope, so a
# name still holds its old value there (which is what makes `n = n + 1` work).
@dataclass(frozen=True)
class Binding:
    target: Pattern
    value: Expr


# A function definition `fn name(params): body`. It binds `name` to a callable
# and evaluates to `Unit` (a definition, like a binding). Each parameter is a
# pattern, so `fn first((x, y)): x` destructures its argument.
@dataclass(frozen=True)
class Function:
    name: str
    parameter: ProductPattern
    body: Expr


# A call `callee(arguments)` — application of a function to positional values.
@dataclass(frozen=True)
class Call:
    callee: Expr
    arguments: tuple[Expr, ...]


@dataclass(frozen=True)
class Member:
    value: Expr
    name: str


@dataclass(frozen=True)
class VariantCase:
    constructor: str
    pattern: Pattern | None
    body: Expr


@dataclass(frozen=True)
class Match:
    value: Expr
    cases: tuple[VariantCase, ...]


Expr = (
    IntLiteral
    | StringLiteral
    | BoolLiteral
    | VariantLiteral
    | Variable
    | Use
    | ProductLiteral
    | Binding
    | Function
    | Call
    | Member
    | Match
    | Conditional
    | WhileLoop
    | ForLoop
    | Block
    | Negate
    | Not
    | Add
    | Subtract
    | Multiply
    | Divide
    | LessThan
    | GreaterThan
    | LessOrEqual
    | GreaterOrEqual
    | Equal
    | NotEqual
    | And
    | Or
)


# Infix operators: token type -> (binding power, AST constructor).
# Higher binding power binds tighter; all are left-associative.
# Binding powers start at 1; 0 is the floor passed to `expression` to parse a
# full expression (so every real operator binds tighter than "parse anything").
_INFIX: dict[type[Token], tuple[int, Callable[[Expr, Expr], Expr]]] = {
    OrToken: (1, Or),
    AndToken: (2, And),
    EqualToken: (3, Equal),
    NotEqualToken: (3, NotEqual),
    LessThanToken: (4, LessThan),
    GreaterThanToken: (4, GreaterThan),
    LessOrEqualToken: (4, LessOrEqual),
    GreaterOrEqualToken: (4, GreaterOrEqual),
    PlusToken: (5, Add),
    MinusToken: (5, Subtract),
    StarToken: (6, Multiply),
    SlashToken: (6, Divide),
}

# Prefix operators `-` (negate) and `!` (not) bind tighter than any binary
# operator, so `-2*3` is `(-2)*3` and `!a == b` is `(!a) == b`.
_PREFIX_BP = 7

# Assignment `=` is the loosest operator of all — looser than every `_INFIX`
# entry (which start at 1) — and right-associative, so `a = b = c` groups as
# `a = (b = c)`. Its already-parsed left side is reinterpreted as a pattern.
_ASSIGN_BP = 0


RESERVED_NAMES = frozenset({
    "True", "False", "None", "Some", "Ok", "Err", "if", "else", "while",
    "for", "fn", "match", "use",
})


class _Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens: list[Token] = tokens
        self.position: int = 0

    def at_end(self) -> bool:
        return self.position >= len(self.tokens)

    def peek(self) -> Token | None:
        return None if self.at_end() else self.tokens[self.position]

    def after_dedent(self) -> bool:
        return self.position > 0 and isinstance(self.tokens[self.position - 1], DedentToken)

    def expression(self, min_bp: int) -> Result[Expr]:
        if isinstance(self.peek(), LeftBraceToken):
            if _ASSIGN_BP < min_bp:
                return Err(RizParseError())
            target = self._named_pattern()
            if isinstance(target, Err) or not isinstance(self.peek(), EqualsToken):
                return Err(RizParseError())
            self.position += 1
            right = self.expression(_ASSIGN_BP)
            if isinstance(right, Err):
                return right
            return Ok(Binding(target.value, right.value))
        left = self._operand()
        if isinstance(left, Err):
            return left
        node = left.value
        while not self.after_dedent() and (token := self.peek()) is not None:
            if isinstance(token, EqualsToken):
                if _ASSIGN_BP < min_bp:
                    break
                self.position += 1
                target = self._as_pattern(node)
                if isinstance(target, Err):
                    return target
                # Right-associative: parse the RHS at the same binding power.
                right = self.expression(_ASSIGN_BP)
                if isinstance(right, Err):
                    return right
                node = Binding(target.value, right.value)
                continue
            infix = _INFIX.get(type(token))
            if infix is None:
                break
            bp, make = infix
            if bp < min_bp:
                break
            self.position += 1
            right = self.expression(bp + 1)
            if isinstance(right, Err):
                return right
            node = make(node, right.value)
        return Ok(node)

    def primary(self) -> Result[Expr]:
        token = self.peek()
        if isinstance(token, IntegerToken):
            self.position += 1
            return Ok(IntLiteral(token.value))
        if isinstance(token, StringToken):
            self.position += 1
            return Ok(StringLiteral(token.value))
        if isinstance(token, IdentifierToken):
            self.position += 1
            if token.name == "True":
                return Ok(BoolLiteral(True))
            if token.name == "False":
                return Ok(BoolLiteral(False))
            if token.name == "if":
                return self._conditional()
            if token.name == "while":
                return self._while()
            if token.name == "for":
                return self._for()
            if token.name == "fn":
                return self._function()
            if token.name == "match":
                return self._match()
            if token.name in ("Some", "Ok", "Err"):
                if not isinstance(self.peek(), LeftParenthesisToken):
                    return Err(RizParseError())
                self.position += 1
                value = self.expression(0)
                if isinstance(value, Err) or not isinstance(
                    self.peek(), RightParenthesisToken
                ):
                    return Err(RizParseError())
                self.position += 1
                return Ok(VariantLiteral(token.name, value.value))
            if token.name == "None":
                return Ok(VariantLiteral(token.name, None))
            if token.name == "use":
                return Ok(Use())
            if token.name == "else":
                return Err(RizParseError())  # 'else' with no matching 'if'
            return Ok(Variable(token.name))
        if isinstance(token, LeftParenthesisToken):
            self.position += 1
            if isinstance(self.peek(), RightParenthesisToken):
                self.position += 1
                return Ok(ProductLiteral(()))
            first = self.expression(0)
            if isinstance(first, Err):
                return first
            if isinstance(self.peek(), CommaToken):
                items = [first.value]
                while isinstance(self.peek(), CommaToken):
                    self.position += 1
                    item = self.expression(0)
                    if isinstance(item, Err):
                        return item
                    items.append(item.value)
                if not isinstance(self.peek(), RightParenthesisToken):
                    return Err(RizParseError())
                self.position += 1
                return Ok(ProductLiteral(tuple(items)))
            if not isinstance(self.peek(), RightParenthesisToken):
                return Err(RizParseError())
            self.position += 1
            return first
        if isinstance(token, MinusToken):
            self.position += 1
            operand = self.expression(_PREFIX_BP)
            if isinstance(operand, Err):
                return operand
            return Ok(Negate(operand.value))
        if isinstance(token, NotToken):
            self.position += 1
            operand = self.expression(_PREFIX_BP)
            if isinstance(operand, Err):
                return operand
            return Ok(Not(operand.value))
        return Err(RizParseError())

    def _operand(self) -> Result[Expr]:
        # Calls and member access are postfix operations. They compose from left
        # to right and bind tighter than every operator: `a.b()`, `f().member`.
        base = self.primary()
        if isinstance(base, Err):
            return base
        node = base.value
        while not self.after_dedent():
            if isinstance(self.peek(), DotToken):
                self.position += 1
                name = self.peek()
                if not isinstance(name, IdentifierToken):
                    return Err(RizParseError())
                self.position += 1
                node = Member(node, name.name)
                continue
            if isinstance(self.peek(), LeftParenthesisToken):
                self.position += 1
                arguments: list[Expr] = []
                if not isinstance(self.peek(), RightParenthesisToken):
                    while True:
                        argument = self.expression(0)
                        if isinstance(argument, Err):
                            return argument
                        arguments.append(argument.value)
                        if isinstance(self.peek(), CommaToken):
                            self.position += 1
                            continue
                        break
                if not isinstance(self.peek(), RightParenthesisToken):
                    return Err(RizParseError())
                self.position += 1
                node = Call(node, tuple(arguments))
                continue
            break
        return Ok(node)

    def _function(self) -> Result[Expr]:
        # `fn` already consumed. Parse `<name> ( <params> ) : <body>` — zero or
        # more comma-separated positional patterns.
        name = self.peek()
        if not isinstance(name, IdentifierToken):
            return Err(RizParseError())
        self.position += 1
        if not isinstance(self.peek(), LeftParenthesisToken):
            return Err(RizParseError())
        self.position += 1
        parameters: list[Pattern] = []
        if not isinstance(self.peek(), RightParenthesisToken):  # `fn f():` is empty
            while True:
                parameter = self._pattern()
                if isinstance(parameter, Err):
                    return parameter
                parameters.append(parameter.value)
                if isinstance(self.peek(), CommaToken):
                    self.position += 1
                    continue
                break
        if not isinstance(self.peek(), RightParenthesisToken):
            return Err(RizParseError())
        self.position += 1
        if not isinstance(self.peek(), ColonToken):
            return Err(RizParseError())
        self.position += 1
        body = self._body()
        if isinstance(body, Err):
            return body
        # A call's positional arguments form one product; the function matches
        # that product with this outer pattern. A nested product parameter stays
        # nested: `fn first((x, y))` accepts one product-valued argument.
        return Ok(Function(name.name, ProductPattern(tuple(parameters)), body.value))

    def _conditional(self) -> Result[Expr]:
        # `if` already consumed. Parse `<cond> : <consequent> else : <alt>`.
        # Each part is a full expression; the condition stops at the `:` (which
        # isn't an operator), and the consequent stops at the `else` keyword.
        condition = self.expression(0)
        if isinstance(condition, Err):
            return condition
        if not isinstance(self.peek(), ColonToken):
            return Err(RizParseError())
        self.position += 1
        consequent = self._body()
        if isinstance(consequent, Err):
            return consequent
        keyword = self.peek()
        if not (isinstance(keyword, IdentifierToken) and keyword.name == "else"):
            return Err(RizParseError())
        self.position += 1
        if not isinstance(self.peek(), ColonToken):
            return Err(RizParseError())
        self.position += 1
        alternative = self._body()
        if isinstance(alternative, Err):
            return alternative
        return Ok(Conditional(condition.value, consequent.value, alternative.value))

    def _while(self) -> Result[Expr]:
        # `while` already consumed. Parse `<cond> : <body>` (single-expression
        # body for now; multi-statement bodies await the block-syntax decision).
        condition = self.expression(0)
        if isinstance(condition, Err):
            return condition
        if not isinstance(self.peek(), ColonToken):
            return Err(RizParseError())
        self.position += 1
        body = self._body()
        if isinstance(body, Err):
            return body
        return Ok(WhileLoop(condition.value, body.value))

    def _for(self) -> Result[Expr]:
        target = self.peek()
        if not isinstance(target, IdentifierToken) or target.name in RESERVED_NAMES:
            return Err(RizParseError())
        self.position += 1
        keyword = self.peek()
        if not isinstance(keyword, IdentifierToken) or keyword.name != "in":
            return Err(RizParseError())
        self.position += 1
        iterable = self.expression(0)
        if isinstance(iterable, Err) or not isinstance(self.peek(), ColonToken):
            return Err(RizParseError())
        self.position += 1
        body = self._body()
        if isinstance(body, Err):
            return body
        return Ok(ForLoop(target.name, iterable.value, body.value))

    def _match(self) -> Result[Expr]:
        value = self.expression(0)
        if isinstance(value, Err) or not isinstance(self.peek(), ColonToken):
            return Err(RizParseError())
        self.position += 1
        if not isinstance(self.peek(), NewlineToken):
            return Err(RizParseError())
        self.position += 1
        if not isinstance(self.peek(), IndentToken):
            return Err(RizParseError())
        self.position += 1

        cases: list[VariantCase] = []
        while not isinstance(self.peek(), DedentToken):
            case = self.peek()
            if not isinstance(case, IdentifierToken):
                return Err(RizParseError())
            self.position += 1
            pattern: Pattern | None = None
            if isinstance(self.peek(), LeftParenthesisToken):
                self.position += 1
                parsed_pattern = self._pattern()
                if isinstance(parsed_pattern, Err) or not isinstance(
                    self.peek(), RightParenthesisToken
                ):
                    return Err(RizParseError())
                self.position += 1
                pattern = parsed_pattern.value
            if not isinstance(self.peek(), ColonToken):
                return Err(RizParseError())
            self.position += 1
            body = self._body()
            if isinstance(body, Err):
                return body
            cases.append(VariantCase(case.name, pattern, body.value))
            if isinstance(self.peek(), NewlineToken):
                self.position += 1

        if not cases or not isinstance(self.peek(), DedentToken):
            return Err(RizParseError())
        self.position += 1
        return Ok(Match(value.value, tuple(cases)))

    def _body(self) -> Result[Expr]:
        # The body after a `:` — an inline expression on the same line, or an
        # indented block (NEWLINE, then INDENT…statements…DEDENT).
        if not isinstance(self.peek(), NewlineToken):
            return self.expression(0)  # inline body
        self.position += 1  # consume the NEWLINE
        if not isinstance(self.peek(), IndentToken):
            return Err(RizParseError())  # expected an indented block
        self.position += 1  # consume the INDENT
        statements = self.statements()
        if isinstance(statements, Err):
            return statements
        if not statements.value or not isinstance(self.peek(), DedentToken):
            return Err(RizParseError())  # empty or unterminated block
        self.position += 1  # consume the DEDENT
        if len(statements.value) == 1:
            return Ok(statements.value[0])
        body: Expr = Block(tuple(statements.value))
        return Ok(body)

    def statements(self) -> Result[list[Expr]]:
        # Statements until this level ends (a DEDENT, or end of input). They're
        # separated by NEWLINE — except a block-bodied statement ends with a
        # DEDENT instead, so it needs no NEWLINE after it.
        statements: list[Expr] = []
        while not self.at_end() and not isinstance(self.peek(), DedentToken):
            statement = self.expression(0)
            if isinstance(statement, Err):
                return statement
            statements.append(statement.value)
            if isinstance(self.peek(), NewlineToken):
                self.position += 1  # the separator between statements
            elif self.at_end() or isinstance(self.peek(), DedentToken):
                break  # this statement-list ends here
            elif self.after_dedent():
                continue  # the previous statement was a block — no NEWLINE needed
            else:
                return Err(RizParseError())  # two statements with no separator
        return Ok(statements)

    def _as_pattern(self, expr: Expr) -> Result[Pattern]:
        if isinstance(expr, Variable):
            return Ok(Bind(expr.name))
        if isinstance(expr, ProductLiteral):
            items: list[Pattern] = []
            for item in expr.items:
                pattern = self._as_pattern(item)
                if isinstance(pattern, Err):
                    return pattern
                items.append(pattern.value)
            return Ok(ProductPattern(tuple(items)))
        return Err(RizParseError())

    def _pattern(self) -> Result[Pattern]:
        token = self.peek()
        if isinstance(token, IdentifierToken):
            self.position += 1
            return Ok(Bind(token.name))
        if not isinstance(token, LeftParenthesisToken):
            return Err(RizParseError())
        self.position += 1
        if isinstance(self.peek(), RightParenthesisToken):
            self.position += 1
            return Ok(ProductPattern(()))
        first = self._pattern()
        if isinstance(first, Err):
            return first
        if not isinstance(self.peek(), CommaToken):
            if not isinstance(self.peek(), RightParenthesisToken):
                return Err(RizParseError())
            self.position += 1
            return first
        items = [first.value]
        while isinstance(self.peek(), CommaToken):
            self.position += 1
            item = self._pattern()
            if isinstance(item, Err):
                return item
            items.append(item.value)
        if not isinstance(self.peek(), RightParenthesisToken):
            return Err(RizParseError())
        self.position += 1
        return Ok(ProductPattern(tuple(items)))

    def _named_pattern(self) -> Result[NamedPattern]:
        self.position += 1  # consume `{`
        names: list[str] = []
        while True:
            name = self.peek()
            if not isinstance(name, IdentifierToken) or name.name in names:
                return Err(RizParseError())
            names.append(name.name)
            self.position += 1
            if not isinstance(self.peek(), CommaToken):
                break
            self.position += 1
        if not isinstance(self.peek(), RightBraceToken):
            return Err(RizParseError())
        self.position += 1
        return Ok(NamedPattern(tuple(names)))


def parse(tokens: list[Token]) -> Result[Expr]:
    # A program is the top-level statement-list. A lone statement is returned
    # bare; several become a `Block`. A stray INDENT (unexpected indent) makes
    # the first statement fail; a stray DEDENT leaves tokens past the at_end check.
    parser = _Parser(tokens)
    statements = parser.statements()
    if isinstance(statements, Err):
        return statements
    if not parser.at_end():
        return Err(RizParseError())
    if not statements.value:
        return Err(RizParseError())  # empty program
    if len(statements.value) == 1:
        return Ok(statements.value[0])
    program: Expr = Block(tuple(statements.value))
    return Ok(program)
