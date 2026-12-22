import { useEffect, useState } from 'react';
import { api } from './api.js';

let cache = null;

/** Active category tree, fetched once per page load and shared by all components. */
export default function useCategories() {
  const [tree, setTree] = useState(cache || []);
  useEffect(() => {
    if (cache) return;
    api('/categories/', { auth: false }).then((data) => {
      cache = data;
      setTree(data);
    }).catch(() => {});
  }, []);
  return tree;
}
