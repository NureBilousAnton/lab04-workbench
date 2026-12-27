use std::{collections::HashMap, sync::{Arc, Mutex}, time::Duration};

use crate::{api, errors::Error, models::Schedule};

#[derive(Clone)]
pub struct Cache {
    items: Arc<Mutex<HashMap<i64, Schedule>>>,
}

impl Cache {
    pub async fn get(&self, id: i64) -> Result<Schedule, Error> {
        let mut items = self.items.lock().unwrap();

        if let Some(schedule) = items.get(&id) {
            return Ok(schedule.clone());
        }

        let schedule = api::fetch_schedule(id).await?;
        items.insert(id, schedule.clone());

        Ok(schedule)
    }

    pub async fn refresh_forever(&self) {
        loop {
            let ids: Vec<i64> = self.items.lock().unwrap().keys().copied().collect();
            for id in ids {
                let _ = api::fetch_schedule(id).await;
            }

            std::thread::sleep(Duration::from_secs(60));
        }
    }
}
