import os
import time
import random
import datasets
import requests
from PIL import Image
from tqdm import tqdm
from io import BytesIO
from modelscope import dataset_snapshot_download


class insecta(datasets.GeneratorBasedBuilder):
    def _latest_chrome_ver(self, stable=True):
        self.url = "https://www.modelscope.cn"
        ver = requests.get(
            f"{self.url}/models/Genius-Society/syncers/resolve/master/chrome/version"
        ).text.strip()
        if stable:
            return ver.split(".")[0] + ".0.0.0"

        return ver

    def _info(self):
        self.header = {
            "User-Agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{self._latest_chrome_ver()} Safari/537.36"
        }
        self.bvid = "BV14krgYJE4B"
        self.endpoint = "https://www.missevan.com"

        if self.config.name == "default":
            self.config.name = "image"

        if self.config.name == "image":
            features = {
                "image": datasets.Image(),
                "label": datasets.Value("string"),
                "latin": datasets.Value("string"),
            }

        elif self.config.name == "sound":
            features = {
                "audio": datasets.Value("string"),
                "image": datasets.Image(),
                "label": datasets.Value("string"),
                "latin": datasets.Value("string"),
            }

        elif self.config.name == "video":
            features = {
                "video": datasets.Value("string"),
                "image": datasets.Image(),
                "duration": datasets.Value("duration[s]"),
                "label": datasets.Value("string"),
                "latin": datasets.Value("string"),
            }

        else:
            raise NameError("Invalid subset name!")

        return datasets.DatasetInfo(
            features=datasets.Features(features),
            config_name=self.config.name,
            license="CC-BY-NC-ND",
            version="0.0.1",
            homepage=f"{self.url}/datasets/Genius-Society/{os.path.basename(__file__)[:-3]}",
        )

    def _get_sounds(self, drama_id=73247, page_size=100):
        try:
            response = requests.get(
                f"{self.endpoint}/dramaapi/getdramaepisodedetails",
                params={"drama_id": drama_id, "p": 1, "page_size": page_size},
                headers=self.header,
            )
            response.raise_for_status()
            return response.json()["info"]["Datas"]

        except Exception as e:
            print(f"{e}, retrying...")
            time.sleep(random.randint(3, 5))
            return self._get_sounds()

    def _dld_img(self, url: str):
        try:
            response = requests.get(url, headers=self.header)
            response.raise_for_status()
            return Image.open(BytesIO(response.content))

        except Exception as e:
            print(f"{e}, retrying...")
            return self._dld_img(url)

    # for video
    def _get_videos(self):
        try:
            response = requests.get(
                "https://api.bilibili.com/x/player/pagelist",
                params={"bvid": self.bvid},
                headers=self.header,
            )
            response.raise_for_status()
            return response.json()["data"]

        except Exception as e:
            print(f"{e}, retrying...")
            return self._get_videos()

    def _split_generators(self, dl_manager):
        dataset = []
        if self.config.name == "image":
            data_dir = (
                dataset_snapshot_download(
                    "Genius-Society/insecta",
                    cache_dir=self._cache_downloaded_dir,
                )
                + "/已鉴定"
            )
            for fpath in dl_manager.iter_files([data_dir]):
                if fpath.lower().endswith(".jpg"):
                    dir_name: str = os.path.basename(os.path.dirname(fpath))
                    label, latin = dir_name.split(" ", 1)
                    dataset.append(
                        {
                            "image": fpath,
                            "label": label.strip(),
                            "latin": latin.strip(),
                        }
                    )

        elif self.config.name == "sound":
            files = self._get_sounds()
            for file in tqdm(files, desc="Parsing classes"):
                label, latin = str(file["soundstr"]).split(" ", 1)
                dataset.append(
                    {
                        "audio": f"{self.endpoint}/soundiframe/{file['id']}?type=small",
                        "image": self._dld_img(file["front_cover"]),
                        "label": label.strip(),
                        "latin": latin.strip(),
                    }
                )

        else:  # video
            files = self._get_videos()
            for file in tqdm(files, desc="Parsing classes"):
                label, latin = str(file["part"]).split(" ", 1)
                dataset.append(
                    {
                        "video": f"https://player.bilibili.com/player.html?bvid={self.bvid}&p={file['page']}",
                        "image": self._dld_img(file["first_frame"]),
                        "duration": file["duration"],
                        "label": label.strip(),
                        "latin": latin.strip(),
                    }
                )

        random.shuffle(dataset)
        return [
            datasets.SplitGenerator(
                name=datasets.Split.TRAIN,
                gen_kwargs={"files": dataset},
            )
        ]

    def _generate_examples(self, files):
        for i, fpath in enumerate(files):
            yield i, fpath
