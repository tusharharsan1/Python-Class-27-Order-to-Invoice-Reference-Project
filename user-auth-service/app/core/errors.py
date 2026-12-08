class AppError(Exception):
    status_code = 500


class EmailTakenError(AppError):
    status_code = 409


class InvalidCredentialsError(AppError):
    status_code = 401


class ForbiddenError(AppError):
    status_code = 403


class LoginFailedError(AppError):
    status_code = 400
