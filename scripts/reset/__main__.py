"""yaml-pg の全データを削除する管理コマンド。make reset CONFIRM=yes から呼ぶ。"""

from sqlalchemy import create_engine

from backend.repositories.postgres import reset_database
from backend.settings import Settings

if __name__ == "__main__":
    reset_database(create_engine(Settings().postgres_url()), "yaml_demo")
    print("yaml_demo の業務データ・監査を削除しました。seed は投入していません。")
