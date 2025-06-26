#!/bin/bash

echo "Starting bulk image scraping process..."

batch_count=0
total_scraped_session=0

while [ $batch_count -lt 400 ]; do
    batch_count=$((batch_count + 1))
    
    # Execute batch
    result=$(curl -b admin_cookies.txt -X POST http://localhost:5000/admin/scrape-images \
        -H "Content-Type: application/json" -s 2>/dev/null)
    
    # Parse results
    scraped=$(echo "$result" | grep -o '"scraped":[0-9]*' | cut -d: -f2)
    total_batch=$(echo "$result" | grep -o '"total":[0-9]*' | cut -d: -f2)
    
    # Update session counter
    if [ ! -z "$scraped" ]; then
        total_scraped_session=$((total_scraped_session + scraped))
    fi
    
    # Progress reporting
    if [ $((batch_count % 40)) -eq 0 ]; then
        echo "Batch $batch_count: Session total +$total_scraped_session images"
    fi
    
    # Exit if no more products
    if [ "$total_batch" = "0" ]; then
        echo "Completed at batch $batch_count - no more products to process"
        break
    fi
    
    # Small delay to be respectful
    sleep 0.6
done

echo "Bulk scraping session completed"
echo "Total images scraped in this session: $total_scraped_session"
